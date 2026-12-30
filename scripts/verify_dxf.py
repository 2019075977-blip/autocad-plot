"""Read the *saved* DXF. Check measured geometry independently of displayed values."""
from pathlib import Path
from collections import Counter
import re,math,json,sys
import ezdxf

EPS=1e-5


def ensure(ok, reason):
    if not ok:
        raise ValueError(reason)


def close(u,v,t=EPS):
    return math.isclose(u,v,rel_tol=1e-9,abs_tol=t)


def read(path):
    doc=ezdxf.readfile(str(path))
    audit=doc.audit()
    ensure(not audit.errors and not audit.fixes, f"DXF 需修复，错误 {len(audit.errors)}，修复 {len(audit.fixes)}")
    return doc


def display_text(text):
    return re.sub("%%[cC]|⌀","Ø",text).replace(",",".").replace("%%d","°")


def check_display(d,cfg,raw,post,expected):
    """Validate the whole displayed dimension, including counts and symmetric tolerances."""
    block=d.get_geometry_block()
    ensure(block is not None and len(block)>0,"缺少尺寸展示块")
    labels=list(block.query("MTEXT TEXT"))
    ensure(len(labels)==1 and not labels[0].dxf.get("invisible",0),
           f"尺寸 {d.dxf.handle} 缺少单一可见读数，拆分展示需专门复核")
    shown=display_text(labels[0].plain_text())
    pattern=display_text(raw if raw and raw!="<>" else post or "<>")
    if raw and raw!="<>" and post and post!="<>":
        ensure(pattern==display_text(post),"标注模板和显示覆盖冲突")
    if pattern=="<>":
        pattern={3:"Ø<>",4:"R<>"}.get(d.dimtype,pattern)
    digits=int(cfg.get("dimdec",2))
    if d.dimtype in (2,5):
        ensure(cfg.get("dimaunit",0)==0,"角度标注需要十进制度或专门复核")
        angular_digits=cfg.get("dimadec",-1)
        if angular_digits>=0:
            digits=int(angular_digits)
        pattern+="°"
    ensure(0<=digits<=8 and not cfg.get("dimlim",0),"极限尺寸或特殊精度须专门复核")
    before,after=pattern.split("<>")
    token=r"([0-9]+(?:\.[0-9]+)?)"
    expr=re.escape(before)+token+re.escape(after)
    if cfg.get("dimtol",0):
        expr+="±"+token
    match=re.fullmatch(expr,shown)
    ensure(match is not None,f"尺寸 {d.dxf.handle} 展示文字与动态格式不符 {shown!r}")
    value=float(match[1])
    ensure(value>0 and abs(value-expected)<=.5*(10**-digits)+1e-7,
           f"展示块与几何数值不符 {shown!r} / {expected}")
    if cfg.get("dimtol",0):
        tolerance=float(match[2])
        upper=float(cfg.get("dimtp",0))
        lower=float(cfg.get("dimtm",0))
        ensure(tolerance>0 and close(upper,tolerance,1e-9) and close(lower,tolerance,1e-9),
               "展示公差与标注上下偏差不符，非对称公差须专门复核")


def number(d):
    raw=d.dxf.get("text","")
    # Only a native placeholder, a count, a diameter/radius prefix and approved suffixes.
    ensure(not raw or re.fullmatch(r"(?i)(?:[1-9]\d*[-×])?(?:%%c|⌀|Ø|R)?<>(?: (?:通孔|均布|[A-Za-z]\d{1,2}))?",raw),
           f"尺寸 {d.dxf.handle} 存在固定值、隐藏或未认可的覆盖文字 {raw!r}")
    cfg=d.override()
    ensure(close(float(cfg.get("dimlfac",1)),1) and not cfg.get("dimalt",0)
           and close(float(cfg.get("dimrnd",0)),0),f"尺寸 {d.dxf.handle} 的换算、双单位或舍入待核对")
    post=cfg.get("dimpost","")
    ensure(post in ("","<>","%%c<>","%%c<> H7","2-M<>×1.75-6H","2-M<>x1.75-6H") or
           re.fullmatch(r"(?i)(?:[1-9]\d*[-×])?(?:%%c|R)?<>(?: (?:通孔|均布|[A-Za-z]\d{1,2}))?",post or ""),
           f"未批准的标注样式前后缀 {post}")
    a=d.dxf
    if d.dimtype==0:
        th=math.radians(a.get("angle",0))
        u,v=a.defpoint2,a.defpoint3
        expected=abs((u.x-v.x)*math.cos(th)+(u.y-v.y)*math.sin(th))
    elif d.dimtype==1:
        expected=(a.defpoint2-a.defpoint3).magnitude
    elif d.dimtype in (3,4):
        expected=(a.defpoint-a.defpoint4).magnitude
    elif d.dimtype in (2,5):
        expected=float(d.get_measurement())
    else:
        raise ValueError(f"标注类型 {d.dimtype} 需单独验收")
    ensure(expected>EPS and close(abs(float(d.get_measurement())),expected),"定义点与 DXF 实测不符")
    if a.hasattr("actual_measurement") and a.actual_measurement!=-1:
        cached=math.degrees(a.actual_measurement) if d.dimtype in (2,5) else a.actual_measurement
        ensure(close(abs(cached),expected),f"尺寸 {a.handle} 缓存测量与定义点不符")
    check_display(d,cfg,raw,post,expected)
    return round(expected,7)


def layout_dimensions(doc):
    """Read all direct dimensions before a host can regenerate their display blocks."""
    result={}
    for layout in doc.layouts:
        dimensions=layout.query("DIMENSION")
        if len(dimensions):
            result[layout.name]=sorted(number(e) for e in dimensions)
    return result


def shape_signature(e):
    typ=e.dxftype()
    a=e.dxf
    point=lambda p:[round(float(x),6) for x in tuple(p)[:3]]
    if typ=="LINE":
        return (typ,a.layer,sorted([point(a.start),point(a.end)]))
    if typ in ("CIRCLE","ARC"):
        return (typ,a.layer,point(a.center),round(a.radius,6),
                [round(a.start_angle%360,6),round(a.end_angle%360,6)] if typ=="ARC" else [])
    if typ=="ELLIPSE":
        return (typ,a.layer,point(a.center),point(a.major_axis),round(a.ratio,7),round(a.start_param,6),round(a.end_param,6))
    if typ=="LWPOLYLINE":
        return (typ,a.layer,e.closed,[[round(float(v),6) for v in pt] for pt in e.get_points("xyb")])
    if typ=="INSERT":
        return (typ,a.layer,a.name,point(a.insert),round(a.rotation,6))
    if typ=="DIMENSION":
        return (typ,a.layer,e.dimtype,number(e))
    return (typ,a.layer)


def anchored(m,p):
    """Verify a dimension witness is on actual geometry, a real center or axis."""
    def line(a,b):
        x,y=b[0]-a[0],b[1]-a[1]
        size=x*x+y*y
        if size<1e-12:
            return False
        f=((p.x-a[0])*x+(p.y-a[1])*y)/size
        return -EPS<=f<=1+EPS and math.hypot(p.x-a[0]-f*x,p.y-a[1]-f*y)<EPS
    for e in m:
        d=e.dxf
        k=e.dxftype()
        if k=="LINE" and line(d.start,d.end):
            return True
        if k in ("ARC","CIRCLE"):
            dist=(d.center-p).magnitude
            if dist<EPS:
                return True
            if close(dist,d.radius):
                ang=math.degrees(math.atan2(p.y-d.center.y,p.x-d.center.x))
                if k=="CIRCLE" or (ang-d.start_angle)%360<=(d.end_angle-d.start_angle)%360+EPS:
                    return True
        if k=="LWPOLYLINE":
            points=list(e.get_points("xyb"))
            if e.closed and points:
                points.append(points[0])
            if any(abs(a[2])<1e-10 and line(a,b) for a,b in zip(points,points[1:])):
                return True
        if k=="POINT" and (d.location-p).magnitude<EPS:
            return True
    return False


def check(doc,expected=None):
    exp=expected or {}
    ensure(set(exp)<=set("units counts layers dimensions circles arcs allow_polygons".split()),"DXF 验收字典含未知条件")
    space=doc.modelspace()
    counts=Counter(e.dxftype() for e in space)
    ensure(sum(counts.values())>0,"DXF 空模型")
    units=doc.header.get("$INSUNITS",0)
    ensure(units==exp.get("units",4),f"模型单位 {units} 不符")
    for key,num in exp.get("counts",{}).items():
        ensure(counts[key]==num,f"实体数 {key}={counts[key]}，应为 {num}")
    for key,weight in exp.get("layers",{}).items():
        ensure(key in doc.layers and doc.layers.get(key).dxf.lineweight==weight,f"图层缺失或线宽不符 {key}")
    dims=sorted(number(e) for e in space.query("DIMENSION"))
    for d in space.query("DIMENSION"):
        if d.dimtype in (0,1):
            for anchor in (d.dxf.defpoint2,d.dxf.defpoint3):
                ensure(anchored(space,anchor),f"标注 {d.dxf.handle} 的界线起点未落在模型几何 {anchor}")
        if d.dimtype not in (3,4):
            continue
        a,b=d.dxf.defpoint,d.dxf.defpoint4
        center=(a+b)*.5 if d.dimtype==3 else a
        radius=(b-center).magnitude
        ensure(any((e.dxf.center-center).magnitude<EPS and close(e.dxf.radius,radius)
                   for e in space.query("CIRCLE ARC")),f"标注 {d.dxf.handle} 没有同心同径的真实轮廓")
    if "dimensions" in exp:
        vals=sorted(exp["dimensions"])
        ensure(len(dims)==len(vals) and all(close(a,b) for a,b in zip(dims,vals)),
               f"实测尺寸 {dims} 与要求 {vals} 不同")
    for key,typ in [("circles","CIRCLE"),("arcs","ARC")]:
        pool=list(space.query(typ))
        for rec in exp.get(key,[]):
            ensure(len(rec)==(3 if typ=="CIRCLE" else 5),"圆弧验收数据不完整")
            def match(e):
                a=e.dxf
                return (close(a.center.x,rec[0]) and close(a.center.y,rec[1]) and close(a.radius,rec[2])
                        and (typ=="CIRCLE" or (close(a.start_angle%360,rec[3]%360) and close(a.end_angle%360,rec[4]%360))))
            hit=next((e for e in pool if match(e)),None)
            ensure(hit is not None,f"找不到原生 {typ} {rec}")
            pool.remove(hit)
    if not exp.get("allow_polygons",True):
        ensure(not counts["LWPOLYLINE"] and not counts["POLYLINE"],"此题禁止多段线")
    # Uniform polygon approximations to round features require manual review.
    suspects=[]
    for e in space.query("LWPOLYLINE POLYLINE"):
        pts=[tuple(p)[:2] for p in (e.vertices() if e.dxftype()=="LWPOLYLINE" else e.points())]
        if len(pts)<5:
            continue
        x1,y1=pts[0];x2,y2=pts[len(pts)//3];x3,y3=pts[2*len(pts)//3]
        det=2*(x1*(y2-y3)+x2*(y3-y1)+x3*(y1-y2))
        if abs(det)<1e-9:
            continue
        u,v,w=x1*x1+y1*y1,x2*x2+y2*y2,x3*x3+y3*y3
        center=((u*(y2-y3)+v*(y3-y1)+w*(y1-y2))/det,(u*(x3-x2)+v*(x1-x3)+w*(x2-x1))/det)
        rr=[math.dist(p,center) for p in pts]
        if max(rr)-min(rr)<max(EPS,max(rr)*1e-6):
            suspects.append(e.dxf.handle)
    ensure(not suspects,f"多段线顶点共圆 {suspects}，需证明确为正多边形或重建圆弧")
    return dict(units=units,counts=dict(counts),dimensions=dims,
                layers={l.dxf.name:l.dxf.lineweight for l in doc.layers},
                dimension_witnesses_checked=True,extents_checked=False,alignment_checked=False)


def verify(path,spec=None):
    from dim_association import audit_document
    doc=read(path)
    result=check(doc,spec)
    result["associations"]=audit_document(doc)
    ensure(result["associations"]["status"]!="FAIL","尺寸关联失败，请运行 dim_association.py 核对")
    return result


if __name__=="__main__":
    spec=json.loads(Path(sys.argv[2]).read_text(encoding="utf-8-sig")) if len(sys.argv)>2 else None
    print(json.dumps(verify(Path(sys.argv[1]),spec),ensure_ascii=False,indent=2))

"""Deterministic 2D editor. No command strings, no in-place writes."""
import argparse
from collections import Counter
from pathlib import Path
import csv,json,math,hashlib
import ezdxf
from ezdxf.math import Vec3
from verify_dxf import check,read,ensure,shape_signature,close
from gb_plate import new_doc


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def vect(x):
    ensure(isinstance(x,(tuple,list)) and len(x)==2 and
           all(type(t) in (int,float) and math.isfinite(t) for t in x),"需有限 XY 坐标")
    return Vec3(*x)


def put(space,role,kind,args):
    attrs={"layer":role}
    if kind=="line":
        a,b=map(vect,args)
        ensure((a-b).magnitude>0,"零长度线")
        return space.add_line(a,b,dxfattribs=attrs)
    if kind in ("circle","arc"):
        ensure(args[1]>0,"半径无效")
        if kind=="circle":
            return space.add_circle(vect(args[0]),args[1],dxfattribs=attrs)
        ensure((args[3]-args[2])%360>0,"弧端点重合")
        return space.add_arc(vect(args[0]),*args[1:],dxfattribs=attrs)
    if kind=="ellipse":
        ensure(0<args[2]<1,"椭圆轴比应在 0 与 1 之间")
        return space.add_ellipse(vect(args[0]),vect(args[1]),*args[2:],dxfattribs=attrs)
    if kind=="poly":
        return space.add_lwpolyline([vect(v).xy for v in args[0]],close=args[1],dxfattribs=attrs)
    if kind=="spline":
        return space.add_spline([vect(v) for v in args[0]],degree=3,dxfattribs=attrs)
    if kind in ("point","xline","ray"):
        return getattr(space,"add_"+kind)(*map(vect,args),dxfattribs=attrs)
    if kind in ("text","mtext"):
        at,h,content=args
        ensure(isinstance(content,str) and "%<" not in content and h>0,"字段或字高无效")
        attrs.update(style="CN",insert=vect(at))
        if kind=="text":
            return space.add_text(content,height=h,dxfattribs=attrs)
        return space.add_mtext(content,dxfattribs=dict(attrs,char_height=h))
    if kind=="solid":
        return space.add_solid(list(map(vect,args[0])),dxfattribs=attrs)
    if kind=="hatch":
        h=space.add_hatch(color=256,dxfattribs=attrs)
        h.set_pattern_fill("ANSI31",scale=args[1],angle=args[2],color=256)
        h.paths.add_polyline_path([vect(v).xy for v in args[0]],is_closed=True)
        return h
    if kind in ("linear","aligned","radius","diameter"):
        kw=dict(dimstyle="MM",dxfattribs=attrs)
        if kind=="linear":
            p1,p2,base,angle=args
            dim=space.add_linear_dim(vect(base),vect(p1),vect(p2),angle=angle,**kw)
        elif kind=="aligned":
            dim=space.add_aligned_dim(vect(args[0]),vect(args[1]),args[2],**kw)
        else:
            method=space.add_radius_dim if kind=="radius" else space.add_diameter_dim
            center,point,label=map(vect,args)
            radius=(point-center).magnitude
            ensure(radius>1e-6 and (label-center).magnitude>1e-6,"半径为零或文字位于圆心")
            def on_arc(e,v):
                if e.dxftype()=="CIRCLE":
                    return True
                a=math.degrees(math.atan2(v.y-center.y,v.x-center.x))
                return (a-e.dxf.start_angle)%360<=(e.dxf.end_angle-e.dxf.start_angle)%360+1e-6
            ensure(any((e.dxf.center-center).magnitude<1e-6 and close(e.dxf.radius,radius)
                       and on_arc(e,point) and on_arc(e,label) for e in space.query("CIRCLE ARC")),
                   "半径或直径没有匹配的原生圆弧，或标注方向越过可见弧段")
            dim=method(center,radius=radius,location=label,**kw)
        dim.render()
        return dim.dimension
    if kind=="insert":
        name,at,values=args
        i=space.add_blockref(name,vect(at),dxfattribs=attrs)
        i.add_auto_attribs(values)
        return i
    raise ValueError(f"不支持的图元 {kind}")


def intersect(a,b,c,d):
    def cross(p,q):return p.x*q.y-p.y*q.x
    den=cross(b-a,d-c)
    ensure(abs(den)>1e-10,"直线平行，不能作唯一交点")
    return cross(c-a,d-c)/den


def edit(m,e,op,params):
    typ=e.dxftype()
    ensure(typ in {"LINE","CIRCLE","ARC","POINT","ELLIPSE"},"只修改明确的简单几何，标注需随后重建")
    if op=="offset":
        dist,=params
        f=e.copy()
        if typ=="LINE":
            u=(f.dxf.end-f.dxf.start).normalize()
            f.translate(-u.y*dist,u.x*dist,0)
        else:
            ensure(typ in ("CIRCLE","ARC") and f.dxf.radius+dist>0,"该偏移方式不适用")
            f.dxf.radius+=dist
        m.add_entity(f)
        return [f]
    if op in ("trim","extend"):
        ensure(typ=="LINE","交界编辑只处理二维直线")
        edge,pts=params
        ensure(edge in ("start","end"),"必须明确修改的端点")
        a,b=(e.dxf.start,e.dxf.end) if edge=="end" else (e.dxf.end,e.dxf.start)
        u=intersect(a,b,*map(vect,pts))
        ensure(0<u<1 if op=="trim" else u>1,"交点不在修剪或延长方向")
        setattr(e.dxf,edge,a+(b-a)*u)
        return [e]
    if op in ("move","copy"):
        f=e if op=="move" else e.copy()
        f.translate(*vect(params[0]))
        if op=="copy":
            m.add_entity(f)
        return [f]
    if op=="mirror":
        x,=params
        def flip(p):return (2*x-p.x,p.y)
        if typ=="LINE":
            return [m.add_line(flip(e.dxf.start),flip(e.dxf.end),dxfattribs={"layer":e.dxf.layer})]
        ensure(typ in ("CIRCLE","ARC"),"镜像仅支持直线、圆和弧")
        f=e.copy()
        f.dxf.center=flip(e.dxf.center)
        if typ=="ARC":
            f.dxf.start_angle=(180-e.dxf.end_angle)%360
            f.dxf.end_angle=(180-e.dxf.start_angle)%360
        m.add_entity(f)
        return [f]
    if op in ("polar","linear_array"):
        count,delta=params
        ensure(type(count) is int and 2<=count<=1000,"阵列数量应包含原件")
        p=vect(delta)
        out=[]
        for n in range(1,count):
            f=e.copy()
            if op=="polar":
                f.translate(*(-p))
                f.rotate_z(math.tau*n/count)
                f.translate(*p)
            else:
                f.translate(*(p*n))
            m.add_entity(f)
            out.append(f)
        return out
    raise ValueError("未定义的编辑操作 "+op)


def process(plan,dest):
    data=json.loads(plan.read_text(encoding="utf-8-sig"),parse_constant=lambda v:(_ for _ in ()).throw(ValueError(v)))
    ensure(set(data)<={"source","layers","blocks","entities","edit","viewports","expect","bindings"}
           and data.get("expect",{}).get("counts"),"输入字段无效或缺少验收数量")
    ensure(dest.suffix.lower()==".dxf" and not dest.exists(),"新文件必须为未占用的 DXF 名称")
    source=None
    if data.get("source"):
        source=(plan.parent/data["source"]).resolve(strict=True)
        before=sha(source)
        doc=read(source)
        ensure(not doc.modelspace().query("DIMENSION") or not data.get("edit"),
               "源图含尺寸，先建立需要同步重建的尺寸清单，禁止只改几何")
    else:
        doc=new_doc()
    m=doc.modelspace()
    lookup={}
    for name,handle in data.get("bindings",{}).items():
        obj=doc.entitydb.get(str(handle))
        ensure(obj is not None and obj.dxf.owner==m.layout_key,"需绑定模型空间实体句柄")
        lookup[name]=obj
    for key,cfg in data.get("layers",{}).items():
        ensure(set(cfg)<={"color","linetype","lineweight"},"图层参数错误")
        if key not in doc.layers:
            doc.layers.add(key)
        doc.layers.get(key).update_dxf_attribs(cfg)
    for key,b in data.get("blocks",{}).items():
        block=doc.blocks.new(key)
        for role,kind,*args in b["entities"]:
            put(block,role,kind,args)
        for tag,x,y in b.get("attributes",[]):
            block.add_attdef(tag,(x,y),height=2.5,dxfattribs={"style":"CN"})
    def add(entry):
        uid,role,kind,*args=entry
        ensure(uid not in lookup and role in doc.layers,"重复 ID 或缺图层")
        lookup[uid]=put(m,role,kind,args)
    for entry in data.get("entities",[]):
        if entry[2] not in ("linear","aligned","radius","diameter"):
            add(entry)
    for uid,op,*params in data.get("edit",[]):
        edit(m,lookup[uid],op,params)
    for entry in data.get("entities",[]):
        if entry[2] in ("linear","aligned","radius","diameter"):
            add(entry)
    for vp in data.get("viewports",[]):
        paper=doc.layouts.new(vp["layout"])
        paper.page_setup(size=(420,297),margins=(0,0,0,0),units="mm")
        v=paper.add_viewport(center=tuple(vp["at"]),size=tuple(vp["size"]),
            view_center_point=tuple(vp["target"]),view_height=vp["size"][1]*vp["denominator"])
        v.dxf.flags=v.dxf.flags|16384
    expect=data["expect"]
    expected_shapes=Counter(repr(shape_signature(e)) for e in m)
    with dest.open("x",encoding=doc.output_encoding) as f:
        doc.write(f)
    saved=read(dest)
    report=check(saved,expect)
    ensure(Counter(repr(shape_signature(e)) for e in saved.modelspace())==expected_shapes,"DXF 回读模型有变化")
    for vp in data.get("viewports",[]):
        hits=[v for v in saved.layouts.get(vp["layout"]).query("VIEWPORT") if v.dxf.id!=1]
        ensure(len(hits)==1 and hits[0].dxf.flags&16384 and close(hits[0].dxf.view_height/hits[0].dxf.height,vp["denominator"]),
               "视口锁定或比例有误")
    ensure(not source or sha(source)==before,"源文件改变")
    report.update(sha256=sha(dest),viewports=len(data.get("viewports",[])),
          attributes={i.dxf.handle:{e.dxf.tag:e.dxf.text for e in i.attribs} for i in saved.modelspace().query("INSERT")})
    return report


def inventory(path):
    doc=read(path)
    m=doc.modelspace()
    report=dict(sha256=sha(path),units=doc.units,model=Counter(e.dxftype() for e in m),
                layouts=doc.layouts.names_in_taborder(),
                entities=[dict(handle=e.dxf.handle,layer=e.dxf.layer,type=e.dxftype()) for e in m],
                fonts=[(style.dxf.name,style.dxf.font) for style in doc.styles],
                external=[(b.name,b.block.dxf.xref_path) for b in doc.blocks if b.block.dxf.flags & 12],
                blocks=[dict(name=i.dxf.name,attrs={a.dxf.tag:a.dxf.text for a in i.attribs}) for i in m.query("INSERT")])
    return report


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("action",choices=["make","inspect","extract"])
    ap.add_argument("input",type=Path)
    ap.add_argument("out",nargs="?",type=Path)
    args=ap.parse_args()
    if args.action=="make":
        ensure(args.out,"请指定新 DXF 路径")
        report=process(args.input,args.out)
    else:
        report=inventory(args.input)
        if args.action=="extract":
            ensure(args.out and args.out.suffix.lower()==".csv","请输入新 CSV 路径")
            with args.out.open("x",encoding="utf-8-sig",newline="") as f:
                w=csv.writer(f)
                w.writerow(["handle","type","layer"])
                for r in report["entities"]:
                    w.writerow([("'"+v if v[:1] in ("+","-","=","@") else v) for v in [r["handle"],r["type"],r["layer"]]])
    print(json.dumps(report,ensure_ascii=False,indent=2))

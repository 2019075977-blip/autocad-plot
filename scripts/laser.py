"""Exact rectangular blanks with round holes and two-bend U covers. No CAM postprocessor."""
import argparse,json,math,csv,hashlib
from pathlib import Path
import ezdxf
from verify_dxf import read,ensure,close


def pos(x):
    ensure(type(x) in (float,int) and math.isfinite(x) and 0<x<1e6,"请输入正的有限毫米数")
    return float(x)


def save(doc,path):
    with path.open("x",encoding="utf8") as file:
        doc.write(file)
    return read(path)


def rectangle(space,x,y,w,h,layer="CUT"):
    return space.add_lwpolyline([(x,y),(x+w,y),(x+w,y+h),(x,y+h)],close=True,dxfattribs={"layer":layer})


def contours(path):
    d=read(path)
    ensure(d.units==4 and len(d.modelspace())>0,"必须为毫米模型")
    boxes=[]
    holes=[]
    cut=0
    for e in d.modelspace():
        ensure(e.dxf.layer=="CUT","切割文件出现非 CUT 对象")
        if e.dxftype()=="CIRCLE":
            holes.append([e.dxf.center.x,e.dxf.center.y,e.dxf.radius])
            cut+=math.tau*e.dxf.radius
        else:
            ensure(e.dxftype()=="LWPOLYLINE" and e.closed and len(e)==4,"仅允许原生圆和闭合矩形")
            pts=e.get_points("xyb")
            xs,ys=zip(*[p[:2] for p in pts])
            x,y=min(xs),min(ys)
            w,h=max(xs)-x,max(ys)-y
            ensure(w>0 and h>0 and all(close(p[2],0) for p in pts),"零面积或伪圆")
            ensure(len(set(zip(xs,ys)))==4 and len(set(xs))==2 and len(set(ys))==2,"轮廓不是矩形")
            ensure(all(close(p[0],q[0]) or close(p[1],q[1]) for p,q in zip(pts,pts[1:]+pts[:1])),"交叉轮廓")
            boxes.append([x,y,w,h])
            cut+=2*(w+h)
    ensure(boxes,"无闭合外框")
    return boxes,holes,cut


def nested(data,dest):
    W,H=map(pos,data["sheet"])
    t=pos(data["thickness"])
    margin,gap=pos(data["edge"]),pos(data["gap"])
    minweb=pos(data["min_web"])
    mind=pos(data["min_hole_d"])
    blocks=[]
    ids=set()
    for item in data["items"]:
        ensure(item["id"] not in ids and item["id"][:1] not in ("=","+","-","@"),"重复或不安全的零件号")
        ids.add(item["id"])
        w,h=pos(item["width"]),pos(item["height"])
        ensure(type(item["qty"])==int and 0<item["qty"]<=1000,"数量超出范围")
        holes=[]
        for X,Y,D in item["holes"]:
            u,v,r=pos(X),pos(Y),pos(D)/2
            ensure(r*2>=mind and min(u,v,w-u,h-v)>=minweb+r,"孔径或孔边距不合格")
            ensure(all(math.hypot(u-X,v-Y)>=r+R+minweb for X,Y,R in holes),"孔间壁厚不足")
            holes.append((u,v,r))
        blocks.extend([(item["id"],w,h,holes)]*item["qty"])
    ensure(blocks,"原始工件为空")
    # Sorted-shelf nesting, no rotation. Intended only for parallel grain direction.
    layout=[]
    x=y=margin
    height=0
    for ident,w,h,holes in sorted(blocks,key=lambda q:(-q[2],-q[1],q[0])):
        if x+w>W-margin:
            x=margin
            y+=height+gap
            height=0
        ensure(x+w<=W-margin and y+h<=H-margin,"本算法无法放入单张板。未生成重叠或越界件")
        layout.append((ident,x,y,w,h,holes))
        height=max(height,h)
        x+=w+gap
    doc=ezdxf.new("R2018",units=4)
    doc.layers.add("CUT",color=1)
    model=doc.modelspace()
    net=total=0
    expected_holes=[]
    for name,x,y,w,h,holes in layout:
        rectangle(model,x,y,w,h)
        net+=w*h
        total+=2*(w+h)
        for u,v,r in holes:
            model.add_circle((x+u,y+v),r,dxfattribs={"layer":"CUT"})
            expected_holes.append((x+u,y+v,r))
            net-=math.pi*r*r
            total+=math.tau*r
    doc.set_modelspace_vport(H*1.2,center=(W/2,H/2))
    target=dest/"CUT.dxf"
    save(doc,target)
    boxes,readholes,length=contours(target)
    ensure(len(boxes)==len(layout) and len(readholes)==len(expected_holes) and close(length,total),"回读数量或切割长度不符")
    for row,pt in zip(expected_holes,readholes):
        ensure(math.dist(row,pt)<1e-5,"孔位或孔径变化")
    clearances=[]
    for i,(x,y,w,h) in enumerate(boxes):
        item=layout[i]
        ensure(math.dist(item[1:5],boxes[i])<1e-5 and min(x,y,W-x-w,H-y-h)>=margin-1e-6,"位置或边距错误")
        for a,b,c,d in boxes[:i]:
            dx=max(a-x-w,x-a-c,0)
            dy=max(b-y-h,y-b-d,0)
            clearances.append(math.hypot(dx,dy))
            ensure(clearances[-1]>=gap-1e-6,"回读发现叠料")
    with (dest/"排版坐标.csv").open("x",encoding="utf-8-sig",newline="") as f:
        writer=csv.writer(f)
        writer.writerow(["序号","图号","X mm","Y mm","宽 mm","高 mm"])
        for n,row in enumerate(layout,1):
            writer.writerow([n,*row[:5]])
    review=ezdxf.readfile(target)
    review.layers.add("STOCK",color=7)
    review.layers.add("ID",color=3)
    m=review.modelspace()
    rectangle(m,0,0,W,H,"STOCK")
    for i,(name,x,y,w,h,holes) in enumerate(layout,1):
        m.add_text(f"{i:02d}  {name}",height=5,dxfattribs={"layer":"ID","insert":(x+w/2-20,y+h/2)})
    save(review,dest/"排版预览_禁止下机.dxf")
    density=pos(data["density_kg_m3"])
    sheet_kg=W*H*t*density/1e9
    money=sheet_kg*pos(data["price_per_kg"])+length/1000*pos(data["cut_price_per_m"])+pos(data["setup_cost"])
    return dict(blanks=len(boxes),holes=len(readholes),closed_paths=len(boxes)+len(readholes),
        net_area_mm2=net,net_utilization=net/(W*H),min_gap_mm=min(clearances) if clearances else None,
        gross_kg=sheet_kg,net_kg=net*t*density/1e9,cut_m=length/1000,estimate_CNY=round(money,2),
        cost_basis="按整板毛重×单价 + 轮廓长度×每米费 + 本批准备费。未含税、运输、折弯、穿孔、余料回收或损耗。示例费率，非报价。",
        checks="逐件查矩形闭合、边距、孔中心及半径、任意两件间距。未做全局最优排料。")


def unfold(p,dest):
    t,r,k,w,h,L=map(pos,(p["thickness"],p["inside_radius"],p["k"],p["outside_width"],p["leg"],p["length"]))
    ensure(0<k<1 and r/t>=pos(p["min_bend_ratio"]),"K 因子或最小折弯半径失败")
    s=r+t
    ensure(h>s and w>2*s,"法兰直段不足")
    ba=math.pi/2*(r+k*t)
    bd=2*s-ba
    flat=w+2*h-2*bd
    positions=[h-s+ba/2,flat-(h-s+ba/2)]
    doc=ezdxf.new("R2018",units=4)
    doc.layers.add("CUT",color=1)
    rectangle(doc.modelspace(),0,0,L,flat)
    doc.set_modelspace_vport(flat*1.2,center=(L/2,flat/2))
    save(doc,dest/"CUT.dxf")
    boxes,holes,perimeter=contours(dest/"CUT.dxf")
    ensure(len(boxes)==1 and not holes and close(boxes[0][3],flat),"展开尺寸错误")
    doc.layers.add("BEND_UP",color=3)
    for y in positions:
        doc.modelspace().add_line((0,y),(L,y),dxfattribs={"layer":"BEND_UP"})
    proof=save(doc,dest/"BEND_禁止下机.dxf")
    bends=[e.dxf.start.y for e in proof.modelspace().query("LINE") if e.dxf.layer=="BEND_UP"]
    ensure(len(bends)==2 and close(sum(bends),flat) and close(bends[1]-bends[0],w-bd),"折弯位置没有回读通过")
    return dict(outside_mm=[L,w,h],flat_mm=[L,flat],bend_count=2,ba_each_mm=ba,bd_each_mm=bd,
                bend_y_mm=bends,cut_m=perimeter/1000,material=p["material"],heat=p["heat"],finish=p["finish"],
                formula="两道 90° 同向折弯。BA=π(R+Kt)/2，BD=2(R+t)−BA，展开宽=外宽+2×外腿长−2×BD。",
                checks="外尺寸仅用于规则 U 形、无折弯避空和开孔。按实际刀具、实测折弯表和回弹复核，试折后再放行。")


def run(data,kind,dest):
    dest.mkdir(parents=True,exist_ok=False)
    result=(nested if kind=="nest" else unfold)(data,dest)
    result.update(units="mm",cut_sha256=sha256(dest/"CUT.dxf"),status="HOLD",
          warning="CUT.dxf 只含名义几何。未加刀缝、微连、引线、补偿及机床工艺。严禁将预览或折弯文件下机。")
    (dest/"check.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf8")
    return result


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("mode",choices=["nest","unfold","verify"])
    cli.add_argument("input",type=Path)
    cli.add_argument("out",type=Path,nargs="?")
    args=cli.parse_args()
    if args.mode=="verify":
        b,h,l=contours(args.input)
        print(json.dumps(dict(rectangles=len(b),circles=len(h),length_mm=l)))
    else:
        ensure(args.out,"指定一个全新目录")
        print(json.dumps(run(json.loads(args.input.read_text(encoding="utf-8-sig")),args.mode,args.out),ensure_ascii=False,indent=2))

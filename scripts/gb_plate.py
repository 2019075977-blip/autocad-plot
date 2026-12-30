"""C06 reference fixture. Native DXF plus an independent geometry acceptance oracle."""
import argparse,json,math
from pathlib import Path
import ezdxf
from ezdxf.enums import TextEntityAlignment
from verify_dxf import verify,read,check,ensure,close,number

FRAME=r"{\Fgdt;b}%%v{\Fgdt;n} 0.05%%v%%vA%%v%%v"
LAYERS={"OUT":50,"FINE":25,"AXIS":25,"HIDDEN":25,"SEC":18,"DIM":25,"BORDER":70,
        "NOTE":25,"GDT":25,"THREAD":25,"DATUM":25,"SURFACE":25}
# Positions are in sheet/model mm, 1:1, first-angle projection.
BORE=(157,301)
THREADS=((102,301),(212,301))
TABLE={"FRONT":(77,256,237,346),"TOP":(77,133,237,157),
       "LEFT":(320,256,344,346),"AA":(364,133,524,157)}
BASE={"units":4,"layers":LAYERS,"allow_polygons":False,
      "counts":{"CIRCLE":3,"ARC":2,"HATCH":4,"DIMENSION":8,"TOLERANCE":1,"INSERT":2},
      "dimensions":[160,90,25,110,45,24,32,12],
      "circles":[[157,301,16],[102,301,5.1],[212,301,5.1]],
      "arcs":[[102,301,6,35,305],[212,301,6,35,305]]}


def new_doc():
    doc=ezdxf.new("R2018",setup=True,units=4)
    doc.header["$MEASUREMENT"]=1
    doc.header["$LTSCALE"]=1.0
    doc.header["$INSUNITS"]=4
    doc.header["$LIMMIN"]=(0,0)
    doc.header["$LIMMAX"]=(594,420)
    doc.styles.add("CN",font="simfang.ttf")
    doc.linetypes.add("GB_AX",[17,12,-2,1,-2],description="center line")
    doc.linetypes.add("GB_HID",[6,4,-2],description="hidden edge")
    for label,width in LAYERS.items():
        doc.layers.add(label,color=7,lineweight=width,
                       linetype={"AXIS":"GB_AX","HIDDEN":"GB_HID"}.get(label,"Continuous"))
    for label,post in [("MM","<>"),("FIT","%%c<> H7"),("TAP","2-M<>×1.75-6H")]:
        doc.dimstyles.new(label,dxfattribs={"dimtxsty":"CN","dimtxt":3.5,"dimlfac":1.,
            "dimasz":3.2,"dimgap":.8,"dimtad":1,"dimexe":2.,"dimexo":1.,"dimtih":0,
            "dimtoh":0,"dimzin":8,"dimdec":3,"dimdsep":46,"dimpost":post,"dimscale":1.})
    doc.appids.add("CAD_SW_QA")
    doc.set_modelspace_vport(450,center=(297,210))
    return doc


def mark(e,*tags):
    e.set_xdata("CAD_SW_QA",[(1000,str(t)) for t in tags])
    return e


def generate():
    doc=new_doc()
    m=doc.modelspace()
    def line(a,b,layer="OUT",space=m):
        return space.add_line(a,b,dxfattribs={"layer":layer})
    def rect(x,y,X,Y,layer="OUT",space=m):
        pts=[(x,y),(X,y),(X,Y),(x,Y)]
        for a,b in zip(pts,pts[1:]+pts[:1]):
            line(a,b,layer,space)
    def text(x,y,label,h=3.5,left=False,space=m,layer="NOTE"):
        ent=space.add_text(label,height=h,dxfattribs={"style":"CN","layer":layer})
        return ent.set_placement((x,y),align=TextEntityAlignment.MIDDLE_LEFT if left else TextEntityAlignment.MIDDLE_CENTER)
    def dim(p1,p2,pos,vertical=False,style="MM",label="length"):
        dim=m.add_linear_dim(pos,p1,p2,angle=90 if vertical else 0,dimstyle=style,
                             dxfattribs={"layer":"DIM"})
        if style!="MM":
            dim["dimpost"]=doc.dimstyles.get(style).dxf.dimpost
        if style=="TAP":
            dim.set_location((354,111),leader=True)
        dim.render()
        mark(dim.dimension,label)
    def arrow(x,y):
        m.add_solid([(x,y),(x-1,y+5),(x+1,y+5)],dxfattribs={"layer":"OUT"})
    def hatch(x,X):
        h=m.add_hatch(color=256,dxfattribs={"layer":"SEC"})
        h.set_pattern_fill("ANSI31",scale=1.0,angle=0,color=256)
        h.paths.add_polyline_path([(x,133),(X,133),(X,157),(x,157)],is_closed=True)
    rect(25,10,584,410,"BORDER")
    # First angle. Direction of the A-A cut is from +Y to -Y.
    for key in ("FRONT","TOP","LEFT"):
        rect(*TABLE[key])
    for cx,cy in THREADS:
        mark(m.add_circle((cx,cy),5.1,dxfattribs={"layer":"OUT"}),"M12x1.75-6H","minor")
        mark(m.add_arc((cx,cy),6,35,305,dxfattribs={"layer":"THREAD"}),"M12x1.75-6H","major")
    m.add_circle(BORE,16,dxfattribs={"layer":"OUT"})
    line((72,301),(242,301),"AXIS")
    for cx,rad in [(102,5.1),(157,16),(212,5.1)]:
        line((cx,301-rad-5),(cx,301+rad+5),"AXIS")
        line((cx,129),(cx,161),"AXIS")
        for sign in (-1,1):
            line((cx+sign*rad,133),(cx+sign*rad,157),"HIDDEN")
            if rad<10:
                line((cx+sign*6,133),(cx+sign*6,157),"HIDDEN")
    for y in [285,317,295.9,306.1,295,307]:
        line((320,y),(344,y),"HIDDEN")
    line((316,301),(348,301),"AXIS")
    for x in [66,248]:
        line((x,296),(x,306))
        line((x,296),(x,318),"FINE")
        arrow(x,296)
        text(x-6,314,"A",5)
    dim((77,346),(237,346),(157,386),label="width")
    dim((77,346),(102,301),(90,368),label="offset")
    dim((102,301),(212,301),(157,368),label="spacing")
    dim((237,256),(237,346),(287,301),True,label="height")
    dim((237,256),(212,301),(267,275),True,label="row")
    dim((237,133),(237,157),(259,145),True,label="thickness")
    # A-A. Section hatch ends on the internal thread's major diameter.
    for a,b in [(364,383),(395,428),(460,493),(505,524)]:
        hatch(a,b)
    for a,b in [(364,383.9),(394.1,428),(460,493.9),(504.1,524)]:
        line((a,133),(b,133))
        line((a,157),(b,157))
    for x in [364,383.9,394.1,428,460,493.9,504.1,524]:
        line((x,133),(x,157))
    for x in [383,395,493,505]:
        line((x,133),(x,157),"THREAD")
    for x in [389,444,499]:
        line((x,128),(x,162),"AXIS")
    text(444,211,"A-A",5)
    dim((428,157),(460,157),(444,183),style="FIT",label="bore")
    dim((383,133),(395,133),(389,107),style="TAP",label="thread")
    # A genuine feature control frame, an extension of the bore dimension, and datum A.
    frame=mark(m.new_entity("TOLERANCE",{"layer":"GDT","dimstyle":"MM","insert":(484,183,0),
                             "content":FRAME,"x_axis_vector":(1,0,0)}),"bore-axis","perpendicularity","0.05","A")
    line((460,183),(484,183),"GDT")
    base=doc.blocks.new("DATUM_A")
    base.add_solid([(-3,0),(3,0),(0,-4)],dxfattribs={"layer":"DATUM"})
    line((0,-4),(0,-14),"DATUM",base)
    rect(-5,-24,5,-14,"DATUM",base)
    text(0,-19,"A",4,False,base,"DATUM")
    m.add_blockref("DATUM_A",(477,133),dxfattribs={"layer":"DATUM"})
    rough=doc.blocks.new("RA_3_2")
    for a,b in [((-3,5.196),(0,0)),((0,0),(7,12.124)),((-3,5.196),(3,5.196)),((7,12.124),(31,12.124))]:
        line(a,b,"SURFACE",rough)
    text(18,16,"Ra 3.2",3.2,False,rough,"SURFACE")
    m.add_blockref("RA_3_2",(512,157),dxfattribs={"layer":"SURFACE"})
    # Teaching notes outside the projection rectangles.
    for x,y,title in ((157,229,"主视图"),(157,107,"俯视图"),(332,229,"左视图")):
        text(x,y,title,4.0)
    text(451,341,"定位板",7)
    text(451,323,"第一角投影     /     比例 1:1",3.8)
    line((389,313),(513,313),"FINE")
    for j,row in enumerate(["01   两个螺纹孔均贯穿板厚。","02   基准 A 为板的安装平面。",
                            "03   中心孔轴线对 A 的垂直度见剖面。"]):
        text(389,299-13*j,row,3.3,True)
    text(40,62,"图样说明",4.3,True)
    for i,txt in enumerate(["示例尺寸单位为 mm，表面粗糙度参数单位为 μm。",
            "螺纹按规定画法表达，未建真实螺旋线。","本图为验收用例，未经制造审批。"]):
        text(40,50-i*10,txt,3.4,True)
    # Title block. Only the values given in the exercise are written.
    rect(404,10,584,58)
    for y in (22,34,46):
        line((404,y),(472,y),"FINE")
    for x in (422,448,472,516):
        line((x,10),(x,58),"FINE" if x<472 else "OUT")
    line((472,34),(584,34))
    line((472,22),(584,22),"FINE")
    line((494,10),(494,34),"FINE")
    for i,v in enumerate(("批准","校核","制图","设计")):
        text(413,16+12*i,v,3)
    for x,y,v,h in [(494,46,"材料待定",3.5),(483,28,"比例",3),(505,28,"幅面",3),
                    (483,16,"1:1",3.2),(505,16,"A2",3.2),(550,46,"定位板",5.4),
                    (550,28,"C06-160",3.6),(550,16,"第 1 张  共 1 张",3)]:
        text(x,y,v,h)
    return doc


def oracle(path,revision=None):
    doc=read(path)
    result=check(doc,BASE)
    from frame_audit import c06
    result["frame"]=c06(doc,revision)
    m=doc.modelspace()
    def edge(a,b,layer):
        def near(p,q):
            return math.dist(tuple(p)[:2],q)<1e-5
        ok=any(e.dxf.layer==layer and ((near(e.dxf.start,a) and near(e.dxf.end,b))
                    or (near(e.dxf.end,a) and near(e.dxf.start,b))) for e in m.query("LINE"))
        ensure(ok,f"缺边或错层 {a} {b} {layer}")
    for tag,(x,y,X,Y) in list(TABLE.items())[:3]:
        pts=[(x,y),(X,y),(X,Y),(x,Y)]
        for a,b in zip(pts,pts[1:]+pts[:1]):
            edge(a,b,"OUT")
    for x in (102,157,212):
        edge((x,129),(x,161),"AXIS")
        edge((x+287,128),(x+287,162),"AXIS")
        radius=16 if x==157 else 5.1
        for sign in (-1,1):
            X=x+radius*sign
            edge((X,133),(X,157),"HIDDEN")
            edge((X+287,133),(X+287,157),"OUT")
    for x in [383,395,493,505]:
        edge((x,133),(x,157),"THREAD")
    for x in [364,524]:
        edge((x,133),(x,157),"OUT")
    edge((316,301),(348,301),"AXIS")
    dim_theory=[
        ((77,346),(237,346),160),((77,346),(102,301),25),
        ((102,301),(212,301),110),((237,256),(237,346),90),
        ((237,256),(212,301),45),((237,133),(237,157),24),
        ((428,157),(460,157),32),((383,133),(395,133),12)]
    for p,q,value in dim_theory:
        hits=[d for d in m.query("DIMENSION") if close(number(d),value)
              and math.dist(tuple(d.dxf.defpoint2)[:2],p)<1e-5
              and math.dist(tuple(d.dxf.defpoint3)[:2],q)<1e-5]
        ensure(len(hits)==1 and hits[0].dxf.get("text","") in ("","<>"),f"尺寸定义点或文字被篡改 {value}")
    posts={e.dxf.dimstyle:e.override().get("dimpost") for e in m.query("DIMENSION")}
    ensure(posts.get("TAP")=="2-M<>×1.75-6H","缺少内螺纹规格")
    ensure(posts.get("FIT")=="%%c<> H7","孔公差带丢失")
    tol=list(m.query("TOLERANCE"))[0]
    ensure(tol.dxf.content==FRAME,"形位公差内容变更")
    ref={e.dxf.name:tuple(e.dxf.insert)[:2] for e in m.query("INSERT")}
    ensure(ref=={"DATUM_A":(477.,133.),"RA_3_2":(512.,157.)},"基准或表面标记位置错误")
    ensure(any(e.dxf.text=="Ra 3.2" for e in doc.blocks.get("RA_3_2").query("TEXT")),"表面参数错误")
    areas=[]
    for h in m.query("HATCH"):
        ensure(h.dxf.pattern_name=="ANSI31" and len(h.paths)==1,"剖面填充不符")
        poly=h.paths[0].vertices
        area=abs(sum(a[0]*b[1]-a[1]*b[0] for a,b in zip(poly,poly[1:]+poly[:1])))/2
        areas.append(round(area,6))
    ensure(sorted(areas)==[456,456,792,792],"剖切实体区域不正确")
    from ezdxf.bbox import extents
    box=extents(m)
    ensure(box.has_data and box.extmin.x>=0 and box.extmin.y>=0 and box.extmax.x<=594 and box.extmax.y<=420,"越过 A2 纸面")
    result.update(extents_checked=True,alignment_checked=True,first_angle={"front_center":[157,301],"top_center":[157,145],
            "left_center":[332,301],"section_center":[444,145]},datum="A",axis_perpendicularity_mm=.05,
            thread="2-M12×1.75-6H",Ra_um=3.2,hatch_area_mm2=sum(areas))
    return result


def main():
    ap=argparse.ArgumentParser(description="C06 定位板的原生 DXF 生成和独立回读")
    ap.add_argument("action",choices=["make","verify"])
    ap.add_argument("path",type=Path)
    args=ap.parse_args()
    if args.action=="make":
        ensure(args.path.suffix.lower()==".dxf" and not args.path.exists(),"仅可新建 DXF")
        with args.path.open("x",encoding="utf8",newline="") as f:
            generate().write(f)
    result=oracle(args.path)
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__=="__main__":
    main()

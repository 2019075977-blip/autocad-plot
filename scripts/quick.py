"""Stable short commands for agents. No generated scripts or editing of original drawings."""
import argparse,json,subprocess,sys,math
from pathlib import Path
from cad import new_dir,clean_id,prepare
from draft import require,real
from gb_plate import generate,oracle

HERE=Path(__file__).resolve().parent


def plate(a):
    width,height,thick,d,margin=[real(v,True) for v in (a.width,a.height,a.thickness,a.hole,a.edge)]
    require(min(width,height)>margin*2+d and margin>d/2,"孔越界或相互干涉")
    k=next((i for i in [1,2,5,10,20,50,100] if width/i<=260 and (height+thick)/i<=138),None)
    require(k is not None and min(width,height)/k>=35 and margin/k>=5,"此图需另行布置视图")
    x,y=218*k,188*k
    u,v=x-width/2,y-height/2
    U,V=u+width,v+height
    bx=[u+margin,U-margin]
    by=[v+margin,V-margin]
    E=[["rect","object",[u,v],[U,V]]]
    for X in bx:
        for Y in by:
            r=d/2
            E.append(["circle","object",[X,Y],r])
            if (X,Y)==(bx[1],by[1]):
                E.append(["diameter",[X+32*k,Y+21*k],"4-<> 通孔"])
            R=r+3*k
            E.extend([["line","axis",[X-R,Y],[X+R,Y]],["line","axis",[X,Y-R],[X,Y+R]]])
    bottom=v-40*k-thick
    E.append(["rect","object",[u,bottom],[U,bottom+thick]])
    for X in bx:
        for dx in (-r,r):
            E.append(["line","hidden",[X+dx,bottom],[X+dx,bottom+thick]])
        E.append(["line","axis",[X,bottom-3*k],[X,bottom+thick+3*k]])
    E.extend([["dim","h",[u,V],[U,V],[x,V+20*k]],
              ["dim","v",[U,v],[U,V],[U+18*k,y]],
              ["dim","v",[U,bottom],[U,bottom+thick],[U+18*k,bottom]],
              ["dim","h",[u,v],[bx[0],by[0]],[u,v-14*k]],
              ["dim","h",[bx[0],by[0]],[bx[1],by[0]],[x,v-14*k]],
              ["dim","v",[u,v],[bx[0],by[0]],[u-15*k,v]],
              ["dim","v",[bx[0],by[0]],[bx[0],by[1]],[u-15*k,y]]])
    return dict(scale=f"1:{k}",entities=E,rules=dict(units=4,min_dimensions=8,no_literal_dims=True,
               holes=[dict(diameter=d,layer="M-OBJECT",centers=[[X,Y] for X in bx for Y in by])]))


def main():
    ap=argparse.ArgumentParser(description="A3 快速出图。所有输入以 mm 计。")
    sub=ap.add_subparsers(dest="task",required=True)
    for name in ["plate","flange","c06"]:
        p=sub.add_parser(name)
        p.add_argument("out",type=Path)
        p.add_argument("--check",action="store_true",help="生成并校验任务，跳过 CAD")
        if name=="c06":continue
        p.add_argument("--id",required=True)
        p.add_argument("--name",default="四孔安装板" if name=="plate" else "连接法兰")
        p.add_argument("--material",default="待定")
        p.add_argument("--heat",default="待定")
        p.add_argument("--finish",default="待定")
        p.add_argument("--revision",default="待定")
        numbers=["width","height","thickness","hole","edge"] if name=="plate" else ["outer","bore","thickness","pcd","hole","count"]
        for arg in numbers:
            p.add_argument("--"+arg,type=int if arg=="count" else float,required=True)
        if name=="flange":
            p.add_argument("--scale",default="1:1")
    args=ap.parse_args()
    out=new_dir(args.out.resolve())
    if args.task=="c06":
        file=out/"C06.dxf"
        with file.open("x",encoding="utf8") as f:generate().write(f)
        oracle(file)
        job=dict(id="C06",source=file.name,paper="A2",scale="1:1",window=[0,0,594,420])
    else:
        job=dict(id=clean_id(args.id),title=args.name,profile="mechanical",paper="A3",orientation="landscape",
            material=args.material,revision=args.revision,notes=["热处理  "+args.heat,"表面处理  "+args.finish,"待签审，请核尺寸、公差与接口。"],
            standards=["GB/T 14665-2012","GB/T 4458.4-2003","GB/T 14692-2008"])
        if args.task=="plate":
            job.update(plate(args))
        else:
            job.update(scale=args.scale,flange=dict(outer_d=args.outer,bore_d=args.bore,thickness=args.thickness,
                pitch_d=args.pcd,hole_d=args.hole,count=args.count))
            job["notes"].insert(0,f"{args.count} 个孔在分度圆上均布。")
    args.language="zh-CN"
    plan=prepare(job,out,args)
    print(out,json.dumps(plan,ensure_ascii=False),flush=True)
    spec=out/"job.json"
    spec.write_text(json.dumps({"jobs":[job]},ensure_ascii=False,indent=2),encoding="utf8")
    if not args.check:
        subprocess.run([sys.executable,"-B",str(HERE/"cad.py"),"run",str(spec),"-o",str(out/"drawings")],check=True)


if __name__=="__main__":main()

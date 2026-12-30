"""Controlled DWG revision for a recognized C06 drawing. General drawings need an approved mapping."""
from pathlib import Path
from collections import Counter
import math,sys,json,argparse,subprocess
from ezdxf.enums import TextEntityAlignment
from verify_dxf import ensure,close,number,read,shape_signature
from gb_plate import oracle
from dxf_ops import sha
import engine


def geometry(doc):
    return Counter(repr(shape_signature(e)) for e in doc.modelspace()
                   if e.dxftype() not in {"TEXT","MTEXT"})


def revise(original,changed,spec):
    oracle(original)
    doc=read(original)
    ins=doc.modelspace()
    before=geometry(doc)
    for name in ("material","heat","finish","new_number","basis"):
        text=spec[name]
        ensure(isinstance(text,str) and 0<len(text.strip())<35 and "%<" not in text and "\n" not in text,"技术条件不完整")
    def exact(text,at):
        labels=[e for e in ins.query("TEXT") if e.dxf.text==text and
                math.dist(tuple(e.dxf.align_point)[:2],at)<.0001]
        ensure(len(labels)==1,"标题栏映射不唯一 "+text)
        return labels[0]
    exact("材料待定",(494,46)).dxf.text=spec["material"]
    exact("C06-160",(550,28)).dxf.text=spec["new_number"]
    for i,text in enumerate(["修订依据   "+spec["basis"],"热处理   "+spec["heat"],"表面处理   "+spec["finish"]]):
        ins.add_text(text,height=3.5,dxfattribs={"layer":"NOTE","style":"CN"}).set_placement(
            (389,255-11*i),align=TextEntityAlignment.MIDDLE_LEFT)
    target=[e for e in ins.query("DIMENSION") if close(number(e),160)]
    ensure(len(target)==1,"160 尺寸不唯一")
    tol=spec["symmetric_mm"]
    ensure(type(tol) in (float,int) and .001<=tol<1,"超出此示例公差范围")
    dim=target[0].override()
    ensure(not dim.get("dimtol",0),"已有公差需要先核对")
    dim.set_tolerance(upper=tol,lower=tol,dec=3)
    dim.render()
    with changed.open("x",encoding="utf8") as f:
        doc.write(f)
    return validate(changed,before,spec)


def validate(path,before,spec):
    doc=read(path)
    oracle(path,spec)
    ensure(geometry(doc)==before,"非目标几何发生变化")
    m=doc.modelspace()
    dims=[e for e in m.query("DIMENSION") if close(number(e),160)]
    cfg=dims[0].override()
    ensure(cfg.get("dimtol")==1 and close(cfg.get("dimtp"),spec["symmetric_mm"])
           and close(cfg.get("dimtm"),spec["symmetric_mm"]),"双向尺寸公差丢失")
    text=[e.dxf.text for e in m.query("TEXT")]
    for key in ("material","heat","finish","new_number","basis"):
        ensure(any(spec[key] in t for t in text),"技术条件回读缺项 "+key)
    return dict(unchanged_geometry=True,dimension_count=len(m.query("DIMENSION")),
                symmetric_mm=cfg.get("dimtp"),drawing=spec["new_number"],status="工艺评审稿")


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("source",type=Path)
    ap.add_argument("spec",type=Path)
    ap.add_argument("out",type=Path)
    args=ap.parse_args()
    out=args.out.resolve()
    out.mkdir(parents=True,exist_ok=False)
    src=args.source.resolve(strict=True)
    before=sha(src)
    spec=json.loads(args.spec.read_text(encoding="utf-8-sig"))
    work=engine.copy_input(src,out)
    ensure(sha(work)==before,"副本不符")
    engine.run(engine.autocad(),work,engine.save("2018",False),"zh-CN",150,out/"extract.log")
    dxf=out/"result.dxf"
    info=revise(dxf,out/"changed.dxf",spec)
    job=dict(id=spec["new_number"],source="changed.dxf",paper="A2",scale="1:1",
             window=[0,0,594,420],rules=dict(no_literal_dims=True,units=4,min_dimensions=8))
    task=out/"drawing.json"
    task.write_text(json.dumps({"jobs":[job]},ensure_ascii=False),encoding="utf8")
    subprocess.run([sys.executable,"-B",str(Path(__file__).resolve().with_name("cad.py")),
                    "run",str(task),"-o",str(out/"release")],check=True)
    edited=out/"release"/job["id"]/(job["id"]+".dxf")
    validate(edited,geometry(read(dxf)),spec)
    ensure(sha(src)==before,"源件哈希异常")
    info.update(source_unchanged=True,source_sha256=before,output_sha256=sha(edited))
    (out/"proof.json").write_text(json.dumps(info,ensure_ascii=False,indent=2),encoding="utf8")
    print(info)


if __name__=="__main__":
    main()

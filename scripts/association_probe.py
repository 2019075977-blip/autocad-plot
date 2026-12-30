"""C01-only disposable exercise. Change the hole radius and measure the native dimension after reopening."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import math

from dim_association import audit_document
import engine
from verify_dxf import ensure, read, check, close


def measure(doc, diameter):
    result=check(doc,dict(counts={"CIRCLE":9,"DIMENSION":5},dimensions=[diameter,20,60,120,160]))
    audit=audit_document(doc)
    hits=[d for d in audit["dimensions"] if d["evidence"]=="PERSISTENT" and d["value"]==diameter]
    ensure(audit["status"]=="PASS" and len(hits)==1,"C01 必须含一条已确认的原生直径关联")
    holes=[e for e in doc.modelspace().query("CIRCLE") if close(2*e.dxf.radius,diameter)]
    ensure(len(holes)==6 and all(e.dxf.layer=="M-OBJECT" for e in holes),"六个真圆与标注不一致")
    ensure(all(re.fullmatch("[0-9A-F]+",e.dxf.handle) for e in holes),"无效对象句柄")
    return {"dimensions":result["dimensions"],"persistent":hits[0]["id"],"holes":len(holes)},holes


def probe(source, out):
    ensure(source.suffix.lower()==".dxf","仅使用课程练习的 C01 DXF")
    before=hashlib.sha256(source.read_bytes()).hexdigest()
    first,holes=measure(read(source),14)
    out.mkdir(parents=True,exist_ok=False)
    exe=engine.autocad()
    steps=[first]
    for number in (1,2):
        dest=out/str(number)
        dest.mkdir()
        copy=engine.copy_input(source if number==1 else out/"1/result.dwg",dest)
        lines=[]
        if number==1:
            for e in holes:
                lines.extend([f'(setq qa (handent "{e.dxf.handle}"))',
                              '(command "_.SCALE" qa "" (cdr (assoc 10 (entget qa))) (/ 8.0 7.0))'])
            lines.append('(command "_.REGEN")')
        engine.run(exe,copy,lines+engine.save("2018",number==1),"zh-CN",150,out/f"read-{number}.log")
        record,changed=measure(read(dest/"result.dxf"),16)
        ensure(record["persistent"]==first["persistent"],"标注句柄变化")
        centers={e.dxf.handle:e.dxf.center for e in holes}
        ensure(set(centers)=={e.dxf.handle for e in changed},"测试中孔对象改变")
        record["max_center_delta_mm"]=max(math.dist(e.dxf.center,centers[e.dxf.handle]) for e in changed)
        ensure(record["max_center_delta_mm"]<1e-6,"测试中孔心变化")
        steps.append(record)
    ensure(before==hashlib.sha256(source.read_bytes()).hexdigest(),"C01 源文件改变")
    return dict(test="C01 controlled radius edit only",checks=steps,source_unchanged=True,
                dwg_reopened=True,scope="Disposable fixture. Section geometry is not regenerated. HOLD")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("c01",type=Path)
    parser.add_argument("out",type=Path)
    args=parser.parse_args()
    result=probe(args.c01.resolve(strict=True),args.out.resolve())
    with (args.out/"evidence.json").open("x",encoding="utf8") as stream:
        json.dump(result,stream,ensure_ascii=False,indent=2)
    print(result)

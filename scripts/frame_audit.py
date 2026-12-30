"""Compare direct DXF title cells and a fixed drawing border against an explicit project profile."""
from pathlib import Path
import argparse
import hashlib
import json

from verify_dxf import read, ensure, close


def digest(data):
    return hashlib.sha256(data).hexdigest()


def point(vec):
    return [round(c, 5) for c in vec[:2]] if isinstance(vec, list) else [round(vec.x,5), round(vec.y,5)]


def inspect_frame(doc, profile, values, authorization=None):
    ensure(doc.header.get("$INSUNITS")==4, "图框须以毫米计")
    layout=doc.layouts.get(profile["layout"])
    x0,y0,x1,y1=profile["title_box"]
    def inside(p):
        return x0-1e-5<=p.x<=x1+1e-5 and y0-1e-5<=p.y<=y1+1e-5
    lines=[]
    cells={}
    for e in layout:
        d=e.dxf
        if e.dxftype()=="LINE" and (d.layer==profile["border_layer"] or
                                    (inside(d.start) and inside(d.end))):
            layer=doc.layers.get(d.layer)
            ensure(not d.get("invisible",0) and not layer.is_off() and not layer.is_frozen(),
                   "图框线被隐藏")
            lines.append([d.layer,layer.dxf.lineweight,*sorted([point(d.start),point(d.end)])])
        elif e.dxftype() in ("TEXT","MTEXT","INSERT"):
            at=d.align_point if e.dxftype()=="TEXT" and (d.halign or d.valign) else d.insert
            if not inside(at):
                continue
            ensure(e.dxftype()=="TEXT","标题区包含未映射图块或多行文字，需单独校核")
            ensure(tuple(point(at)) not in cells, "标题栏重复字段")
            cells[tuple(point(at))]=e
    ensure(sorted(lines)==sorted(profile["segments"]), "图框、标题栏分格、图层或线宽发生变化")
    expected={f["field"] for f in profile["cells"] if "field" in f}
    ensure(set(values)==expected, "图框项目字段不完整或存在额外输入")
    ensure(len(cells)==len(profile["cells"]), "标题栏缺字段或含未授权签名/额外文字")
    for cell in profile["cells"]:
        e=cells.pop(tuple(cell["at"]),None)
        ensure(e is not None, f"标题文字位置错误 {cell['at']}")
        text=values[cell["field"]] if "field" in cell else cell["label"]
        layer=doc.layers.get(e.dxf.layer)
        ensure(isinstance(text,str) and text.strip() and e.dxf.text==text, f"图框字段不一致 {text}")
        ensure(not e.dxf.get("invisible",0) and not layer.is_off() and not layer.is_frozen(),
               "标题栏字段不可见")
        ensure(close(e.dxf.height,cell["height"]) and close(e.dxf.rotation,0) and
               e.dxf.style==profile["text_style"] and e.dxf.layer==profile["text_layer"] and
               (e.dxf.halign,e.dxf.valign)==(1,2), "标题栏样式、方向或对齐错误")
    signature=digest(json.dumps(profile,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode())
    result=dict(template=profile["id"],profile_sha256=signature,segments=len(lines),
                cells=len(profile["cells"]),values=values,geometry="MATCH",
                authority="PENDING",release="HOLD")
    if authorization is not None:
        ensure(authorization["profile_sha256"]==signature and authorization["template"]==profile["id"],
               "批准依据与模板摘要不一致")
        ensure(all(isinstance(authorization.get(k),str) and authorization[k].strip()
                   for k in ["scope","approver","record"]), "缺批准范围、批准人或签审记录")
        ensure(values["drawing"] in authorization["drawings"], "图号超出批准范围")
        result.update(authority="REFERENCE_MATCHED_REVIEW_SIGNATURE",scope=authorization["scope"])
    return result


def c06(doc,revision=None):
    path=Path(__file__).resolve().parents[1]/"assets/c06-frame.json"
    profile=json.loads(path.read_text(encoding="utf8"))
    if revision:
        fields=dict(profile["examples"]["C06-160"],drawing=revision["new_number"],material=revision["material"])
        return inspect_frame(doc,profile,fields)
    text=[e.dxf.text for e in doc.modelspace().query("TEXT") if point(e.dxf.align_point)==[550,28]]
    ensure(len(text)==1 and text[0] in profile["examples"],"未知图号，需独立项目模板")
    return inspect_frame(doc,profile,profile["examples"][text[0]])


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("drawing",type=Path)
    parser.add_argument("profile",type=Path)
    parser.add_argument("drawing_id")
    parser.add_argument("--authorization",type=Path)
    parser.add_argument("--fields",type=Path)
    args=parser.parse_args()
    def load(p):
        return json.loads(p.read_text(encoding="utf-8-sig"))
    profile=load(args.profile)
    values=load(args.fields) if args.fields else profile["examples"][args.drawing_id]
    ensure(values["drawing"]==args.drawing_id,"任务图号不符")
    report=inspect_frame(read(args.drawing),profile,values,load(args.authorization) if args.authorization else None)
    print(json.dumps(report,ensure_ascii=False,indent=2))


if __name__=="__main__":
    main()

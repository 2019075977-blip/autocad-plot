"""Read model-space attribute blocks or the companion drawing's explicit BOM grid."""
from pathlib import Path
from collections import defaultdict
import argparse,csv,json,math,re,hashlib
from verify_dxf import read,ensure
from dxf_ops import sha
from decimal import Decimal


def safe(v):
    return "'"+v if isinstance(v,str) and v.lstrip()[:1] in ("=","-","+","@") else v


def positive(q):
    ensure(re.fullmatch(r"[1-9]\d*",str(q)),f"数量需为正整数 {q!r}")
    return int(q)


def fields_by_tag(insert):
    attrs={}
    for att in insert.attribs:
        k=att.dxf.tag.strip().upper()
        ensure(k not in attrs,"属性标签重复 "+k)
        attrs[k]=att.dxf.text.strip()
    return attrs


def blocks(m,include):
    rows=[]
    seen=set()
    for e in m.query("INSERT"):
        if e.dxf.name not in include:
            continue
        seen.add(e.dxf.name)
        attr=fields_by_tag(e)
        ensure(attr.get("PART_NO") and attr.get("NAME"),"所选块缺少图号或名称 "+e.dxf.handle)
        mult=e.dxf.get("row_count",1)*e.dxf.get("column_count",1)
        rows.append(dict(id=attr["PART_NO"],name=attr["NAME"],qty=positive(attr.get("QTY","1"))*positive(mult),
            unit=attr.get("UNIT","件"),material=attr.get("MATERIAL") or "待定",spec=attr.get("SPEC") or "待定",
            revision=attr.get("REV") or "待定",source=attr.get("SOURCE") or "待定",handle=e.dxf.handle))
    ensure(set(include)==seen,"指定的顶层块名不全，检查嵌套、匿名或外参")
    return rows


def table(m,scale):
    top,bottom=map(float,scale.split(":"))
    ensure(top>0 and bottom>0,"比例必须为正")
    at={}
    for e in m.query("TEXT"):
        p=e.dxf.align_point if e.dxf.hasattr("align_point") else e.dxf.insert
        key=tuple(round(c*top/bottom,3) for c in (p.x,p.y))
        at.setdefault(key,[]).append((e.dxf.text.strip(),e.dxf.handle))
    def row(index):
        v=[at.get((x,55+index*12),[]) for x in (322,344.5,379,406.5)]
        if not any(v):
            return None
        ensure(all(len(f)==1 for f in v),"BOM 栅格有缺项或重叠")
        return [item[0][0] for item in v],",".join(item[0][1] for item in v)
    header=row(0)
    ensure(header and header[0]==["序号","图号","名称","数量"],"只接受本包的 A3 配套明细格")
    rows=[]
    for n in range(1,7):
        r=row(n)
        if r is None:
            continue
        (pos,part,name,qty),ids=r
        ensure(pos==str(n) and n==len(rows)+1 and part and name,"明细序号或位置有误")
        rows.append(dict(id=part,name=name,qty=positive(qty),unit="件",material="待定",
                         spec="待定",revision="待定",source="待定",handle=ids))
    return rows


def extract(path,out,include=(),scale=None,compare=None):
    before=sha(path)
    doc=read(path)
    m=doc.modelspace()
    ensure(bool(include)!=bool(scale),"明确选择块名列表或指定样例表格比例")
    rows=blocks(m,include) if include else table(m,scale)
    ensure(rows,"明细为空")
    grouped={}
    for rec in rows:
        key=rec["id"].casefold()
        if key in grouped:
            old=grouped[key]
            for field in ("name","unit","material","spec","revision","source"):
                ensure(old[field]==rec[field],f"同图号不同 {field}，禁止合并 {rec['id']}")
            old["qty"]+=rec["qty"]
            old["handle"]+=","+rec["handle"]
        else:
            grouped[key]=rec.copy()
    data=list(grouped.values())
    missing=[]
    fields=["id","name","qty"]
    if compare:
        reference=json.loads(compare.read_text(encoding="utf-8-sig"))["rows"]
        actual=sorted((r["id"],r["name"],r["qty"]) for r in data)
        expected=sorted((r["id"],r["name"],r["qty"]) for r in reference)
        ensure(actual==expected,"图号、名称或数量与模型 BOM 不一致")
        by_id={r["id"]:r for r in reference}
        for field in ("unit","material","spec","revision","source"):
            complete=True
            for row in data:
                v=row.get(field,"")
                w=by_id[row["id"]].get(field,"")
                if not include or v in ("","待定","未知","—",None) or w in ("","待定","未知","—",None):
                    missing.append(row["id"]+" / "+field)
                    complete=False
                    continue
                norm=lambda x:re.sub(r"\s+","",str(x)).replace("⌀","Ø").replace("Φ","Ø")
                ensure(norm(v)==norm(w),f"模型 BOM 与属性块 {row['id']} 的 {field} 不同，禁止合并")
            if complete:
                fields.append(field)
    out.mkdir(parents=True,exist_ok=False)
    target=out/"CAD-BOM.csv"
    def cells(r):
        return [safe(r[k]) for k in ("id","name","qty","unit","material","spec","revision","source","handle")]
    with target.open("x",encoding="utf-8-sig",newline="") as fp:
        w=csv.writer(fp)
        w.writerow(["图号","名称","数量","单位","材料","规格","版次","来源","实体句柄"])
        w.writerows(cells(r) for r in data)
    with target.open(encoding="utf-8-sig",newline="") as fp:
        proof=list(csv.reader(fp))[1:]
    ensure(proof==[[str(t) for t in cells(r)] for r in data] and before==sha(path),"CSV 回读失败或源图发生改变")
    result=dict(rows=data,quantity=sum(r["qty"] for r in data),types=len(data),input_sha256=before,
                verified_fields=fields if compare else [],pending=missing,source_unchanged=True,
                scope="顶层属性块" if include else "配套 A3 明细",release="待核，未签发")
    (out/"CAD-BOM.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf8")
    return result


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("source",type=Path)
    parser.add_argument("out",type=Path)
    selector=parser.add_mutually_exclusive_group(required=True)
    selector.add_argument("--block",action="append")
    selector.add_argument("--table-scale")
    parser.add_argument("--compare",type=Path)
    parser.add_argument("--excel",action="store_true")
    opts=parser.parse_args()
    result=extract(opts.source,opts.out,opts.block,opts.table_scale,opts.compare)
    if opts.excel:
        from bom_excel import export
        export(opts.out/"CAD-BOM.json",opts.out/"CAD-BOM.xlsx")
    print(json.dumps(result,ensure_ascii=False,indent=2))

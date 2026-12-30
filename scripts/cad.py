"""Create or convert DWG, DXF and plotted PDFs on a local AutoCAD workstation."""
import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import hashlib
sys.dont_write_bytecode=True
from checks import VERSIONS, check_cad, pdf, poppler
from draft import Drawing, PROFILES, require, ratio, real, requested_holes
import engine

COMMON=set("id profile version style paper orientation scale required_layers standards rules".split())
NEW=set("title layers precision dim_height template frame material discipline revision sheet_no notes note_heading "
        "drawn designed approved checked date font entities flange".split())
EXISTING={"source","sheets","window"}

def clean_id(s):
    require(isinstance(s,str) and s and len(s)<=100 and s==s.strip(" .") and
            not re.search(r'[<>:"/\\|?*\x00-\x1f]',s) and not re.match(r'(?i)^(?:con|prn|aux|nul|com\d|lpt\d)(\.|$)',s),
            f"无效的图号或文件名 {s!r}")
    return s


def load_job(path):
    doc=json.loads(path.read_text(encoding="utf-8-sig"))
    require(isinstance(doc,dict) and set(doc)<={"defaults","jobs"} and
            isinstance(doc.get("jobs"),list) and doc["jobs"], "需要非空 jobs 数组")
    require(isinstance(doc.get("defaults",{}),dict) and all(isinstance(j,dict) for j in doc["jobs"]),
            "defaults 和每个任务都应为 JSON 对象")
    return [{**doc.get("defaults",{}), **row} for row in doc["jobs"]]


def write_json(path,data):
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False)+"\n",encoding="utf-8")


def new_dir(wanted):
    for i in range(10000):
        p=wanted if i==0 else wanted.with_name(wanted.name+f"_{i:03d}")
        try:
            p.mkdir(parents=True,exist_ok=False)
            return p
        except FileExistsError:
            continue
    raise ValueError("输出目录同名过多，请另选路径")


def audit_settings(job,base,offline=False):
    existing="source" in job
    unknown=set(job)-COMMON-(EXISTING if existing else NEW)
    require(not unknown,f"未知字段或生成与转换混用 {sorted(unknown)}")
    clean_id(job["id"])
    require(job.get("profile","mechanical") in PROFILES,"专业代码无效")
    version=job.get("version","2018")
    require(version in VERSIONS, "version 请使用字符串 2018、2013、2010 或 2007")
    require(isinstance(job.get("standards",[]),list) and all(isinstance(s,str) for s in job.get("standards",[])),
            "standards 须为字符串数组")
    require(isinstance(job.get("required_layers",{}),dict), "required_layers 需为对象")
    rules=job.get("rules",{})
    require(isinstance(rules,dict) and set(rules)<={
        "papers","scales","fields","dim_height_min","units","no_literal_dims","no_external",
        "min_dimensions","line_ratio","styles","holes"}, "未知项目规则，请检查 rules")
    requested_holes(job)
    for k in ("papers","scales","fields","styles"):
        if k in rules:
            require(isinstance(rules[k],list) and rules[k] and all(isinstance(x,str) for x in rules[k]),
                    f"rules.{k} 须为非空字符串数组")
    for key in ("no_literal_dims","no_external"):
        require(key not in rules or type(rules[key]) is bool, f"{key} 应为布尔值")
    for key in ("units","min_dimensions"):
        require(key not in rules or type(rules[key]) is int and rules[key]>=0,f"{key} 需为非负整数")
    for field in rules.get("fields",[]):
        require(field in job and isinstance(job[field],str) and job[field].strip(), f"缺少项目必填项 {field}")
    for val in rules.get("scales",[]):
        if val!="fit":
            ratio(val)
    if existing:
        require(not ({"line_ratio","dim_height_min"} & rules.keys()), "已有图的线宽请用 required_layers，字高需复核")
        path=(base/job["source"]).resolve()
        require(path.is_file() and path.suffix.lower() in (".dwg",".dxf"),f"源图不存在或类型不支持 {path}")
        return path,None
    require(isinstance(job.get("title"),str) and job["title"].strip(),"缺少图名 title")
    path=(base/job["template"]).resolve() if "template" in job else (None if offline else engine.seed())
    if path:
        require(path.is_file() and path.suffix.lower() in (".dwt",".dwg"),f"样板不存在或格式有误 {path}")
    obj=Drawing(job)
    if "dim_height_min" in rules:
        require(job.get("dim_height",3.5)>=real(rules["dim_height_min"],True), "标注字高小于项目限制")
    if "line_ratio" in rules:
        thick,thin=(obj.specs[n][2] for n in ("object","thin"))
        require(thin and abs(thick/thin-real(rules["line_ratio"],True))<1e-5, "粗细线宽比不符合项目要求")
    if "min_dimensions" in rules and not job.get("template"):
        require(len(obj.measures)>=rules["min_dimensions"], "输入尺寸标注数量少于项目要求")
    require(rules.get("units",4)==4,"内置新图流程使用毫米，请先统一模型单位")
    return path,obj


def preview_pages(pages):
    return [{k:v for k,v in page.items() if k not in ("commands","file")} for page in pages]


def prepare(job,base,args):
    source,drawing=audit_settings(job,base,offline=True)
    warnings=[]
    if not drawing and not ("sheets" in job or "window" in job or job.get("scale")=="fit"):
        return {"source":str(source),"pending":"运行时读取源图页面设置"}
    pages=engine.plan(job,drawing,None,warnings,args.language)
    return dict(input=str(source or "acadiso.dwt"),pages=preview_pages(pages),warnings=warnings,
                entities=drawing.counts if drawing else {},dimensions=drawing.measures if drawing else [])


def produce(job,base,args,exe,out,record):
    source,drawing=audit_settings(job,base)
    ident=job["id"]
    target=out/ident
    warnings=record["warnings"]
    record["input"]=str(source)
    def digest(path):
        h=hashlib.sha256()
        with path.open("rb") as fp:
            for buf in iter(lambda: fp.read(1<<20),b""):
                h.update(buf)
        return h.hexdigest()
    source_digest=digest(source)
    record["input_sha256"]=source_digest
    record["profile"]=job.get("profile","mechanical" if drawing else "general")
    record["references"]=job.get("standards",[])
    record["rules"]=job.get("rules",{})
    record["required_layers"]=job.get("required_layers",{})
    if drawing and job.get("frame",True):
        warnings.append("使用通用示例标题栏，正式交付前核对项目模板和签审信息")
    if drawing and not drawing.measures:
        warnings.append("未生成原生尺寸标注，请确认该图是否需要尺寸")
    if not record["references"]:
        warnings.append("未指定项目标准清单，需按用途确认适用标准")
    info=None
    if not drawing:
        info=engine.inspect(exe,source,out,args.language,args.timeout,out/"logs"/(ident+".inspect.log"),
                            strict_dimensions=True)
        record["source_layouts"]=[r["name"] for r in info["layouts"]]
        if info["external_files"]:
            warnings.append("临时副本可能无法解析相对路径，请逐项检查外部文件和最终 PDF")
    pages=engine.plan(job,drawing,info,warnings,args.language)
    record["pages"]=preview_pages(pages)
    version=job.get("version","2018")
    commands=[line for p in pages for line in p["commands"]]
    # Preserve the original active tab, UCS and saved setups when translating a drawing.
    if drawing:
        lines=drawing.lines+commands+engine.save(version)
    else:
        lines=engine.save(version)+commands
    with tempfile.TemporaryDirectory(dir=out,prefix="build-") as tmp:
        root=Path(tmp)
        work=engine.copy_input(source,root)
        log=engine.run(exe,work,lines,args.language,args.timeout,out/"logs"/(ident+".log"))
        if re.search(r"(?i)未找到字体|替换字体|替换为|font substitution|substituting|not found|未解析|unresolved|无法找到|未找到外部参照",log):
            warnings.append("控制台提示资源缺失或替代，请检查日志中的字体、外部参照和打印样式")
        cad=check_cad(root,version,drawing,job,warnings)
        from verify_dxf import read,check,shape_signature,layout_dimensions
        from collections import Counter
        from dim_association import audit_document
        record["association_checks"]=dict(info.get("association_checks",{})) if info else {}
        def reopen(path,stage):
            doc=read(path)
            audit=audit_document(doc)
            record["association_checks"][stage]=audit
            require(audit["status"]!="FAIL","尺寸关联检查失败，查看 association_checks")
            if audit["status"]=="REVIEW":
                warnings.append(stage+" 部分尺寸关联或图元需人工复核，请查 association_checks")
            check(doc,{"units":cad["units"]})
            dimensions=layout_dimensions(doc)
            if info:
                require(dimensions==info["verified_layout_dimensions"],"导出后各布局的直接标注值与源图不一致")
            return Counter(repr(shape_signature(e)) for e in doc.modelspace()),dimensions
        first=reopen(root/"result.dxf","dxf")
        # Independent process reopens the saved DWG, not the active database.
        checkdir=root/"readback"
        checkdir.mkdir()
        proof=engine.copy_input(root/"result.dwg",checkdir)
        engine.run(exe,proof,engine.save(version,False),args.language,args.timeout,out/"logs"/(ident+".reopen.log"))
        second=reopen(checkdir/"result.dxf","dwg")
        require(first==second,"DWG 重开后模型几何、标注或图层与 DXF 不一致")
        require(source_digest==digest(source),"源文件摘要有变化，停止交付")
        record["dwg_reopened"]=True
        record["source_unchanged"]=True
        record["readback_model_entities"]=sum(second[0].values())
        record["verified_layout_dimensions"]=second[1]
        record["cad"]=cad
        if info:
            require(info["entities"]==cad["entities"],"转换前后实体数量或类型改变，请检查对象兼容性")
        publish=root/"deliver"
        publish.mkdir()
        for ext in (".dwg",".dxf"):
            shutil.copyfile(root/("result"+ext),publish/(ident+ext))
        for i,page in enumerate(pages,1):
            path=root/page["file"]
            require(path.is_file(),f"没有生成布局 {page['layout']} 的 PDF，请查打印设备、图幅、样式")
            record["pages"][i-1].update(pdf(path,page["size"],drawing and job.get("frame",True),warnings))
            suffix=f"-{i:02d}" if len(pages)>1 else ""
            name=ident+suffix+".pdf"
            record["pages"][i-1]["pdf"]=name
            shutil.copyfile(path,publish/name)
        saved=job.copy()
        for key in ("source","template"):
            if key in saved:
                saved[key]=str(source)
        write_json(publish/"job.json",{"jobs":[saved]})
        # On Windows a renamed TemporaryDirectory retains a private ACL. Copy the
        # verified deliverables into a sibling that inherits the project permissions.
        ready=out/("."+root.name+".ready")
        shutil.copytree(publish,ready)
        ready.rename(target)
        record["files"]=[str(p.relative_to(out)) for p in sorted(target.iterdir())]
        record["status"]="已出图，待专业复核"


def summary(out,items):
    write_json(out/"report.json",items)
    lines=["# AutoCAD 出图校核记录","",
           "仅记录文件与制图参数检查。投影、尺寸链、公差配合、专业内容、签审和适用标准条款需另行复核。",""]
    for rec in items:
        lines += [f'## {rec["id"]}　{rec["status"]}',""]
        if rec.get("error"):
            lines += [f'- {rec["error"]}',""]
        if "cad" in rec:
            cad=rec["cad"]
            lines += [f'- {cad["version"]}，{sum(cad["entities"].values())} 个实体，{len(cad["layers"])} 个图层，{cad["entities"].get("DIMENSION",0)} 个尺寸标注。']
            if cad.get("matched_circles"):
                lines += [f'- 已从 DXF 逐一核对 {cad["matched_circles"]} 个圆的图层、圆心与直径。']
            if cad["measurements"] and len(cad["measurements"])<=24:
                lines += ["- 标注读数为 "+"、".join(f"{n:.7g}" for n in cad["measurements"])+"。"]
        if rec.get("references"):
            lines+=["- 项目列明的参考标准为 "+"、".join(rec["references"])+"。"]
        if rec.get("files"):
            if rec.get("dwg_reopened"):
                lines+=["- 已在独立进程重开 DWG，对照 DXF 的模型实体、尺寸与图层，并复核源文件摘要。"]
            if rec.get("rules"):
                labels={"units":"图形单位","papers":"图幅","scales":"打印比例","fields":"任务必填项",
                        "styles":"打印样式","dim_height_min":"标注字高","line_ratio":"粗细线宽比",
                        "min_dimensions":"标注数量","no_literal_dims":"标注值覆盖","no_external":"外部参照",
                        "holes":"指定孔径与定位"}
                names=[labels[k] for k,v in rec["rules"].items() if v is not False and v!=[]]
                if names:
                    lines+=["- 已按任务配置核对"+"、".join(names)+"。"]
            if rec.get("required_layers"):
                lines+=["- 已核对项目图层 "+"、".join(rec["required_layers"])]
        for page in rec.get("pages",[]):
            if "pdf" in page:
                w,h=page["page_mm"]
                lines += [f'- {page["pdf"]}　{page["layout"]}　{page["paper"]}　{w} × {h} mm　打印比例 {page["scale"]}　{page["style"]}']
        lines.extend("- "+w for w in rec["warnings"])
        lines.append("")
    (out/"校核记录.md").write_text("\n".join(lines),encoding="utf-8")


def main():
    parser=argparse.ArgumentParser(description="AutoCAD 批量生成 DWG、DXF、PDF 并读回校核")
    parser.add_argument("action",choices=["check","run","inspect","batch"])
    parser.add_argument("input",type=Path,help="任务 JSON、单张源图（inspect）或文件夹（batch）")
    parser.add_argument("-o","--out",type=Path,default=Path("CAD输出"))
    parser.add_argument("--language",choices=["zh-CN","en-US"],default="zh-CN")
    parser.add_argument("--timeout",type=int,default=180,help="每个控制台进程限时秒数")
    parser.add_argument("--model-fit",action="store_true",help="batch 仅作模型全图适配预览")
    parser.add_argument("--strict-dimensions",action="store_true",help="inspect 核对模型和各布局的直接尺寸与展示文字")
    parser.add_argument("--paper",choices=list(engine.PAPERS),help="仅用于 batch --model-fit")
    args=parser.parse_args()
    require(not args.strict_dimensions or args.action=="inspect","严格盘点参数仅用于 inspect")
    require(args.timeout>0 and (not args.model_fit or args.action=="batch") and
            (not args.paper or args.model_fit), "超时或批处理选项有误")
    path=args.input.resolve()
    base=path.parent
    if args.action=="inspect":
        require(path.is_file() and path.suffix.lower() in (".dwg",".dxf"),"inspect 需要 DWG 或 DXF")
        out=new_dir(args.out.resolve())
        data=engine.inspect(engine.autocad(),path,out,args.language,args.timeout,out/"inspect.log",
                            strict_dimensions=args.strict_dimensions)
        write_json(out/"inspect.json",data)
        print(out/"inspect.json")
        return 0
    if args.action=="batch":
        files=sorted(p for p in path.iterdir() if p.is_file() and p.suffix.lower() in (".dwg",".dxf"))
        require(files,"文件夹内无 DWG 或 DXF")
        jobs=[]
        for f in files:
            row={"id":f.stem+"-"+f.suffix[1:].upper(),"source":str(f)}
            if args.model_fit:
                row.update(scale="fit",paper=args.paper or "A3")
            jobs.append(row)
    else:
        jobs=load_job(path)
    if args.action=="check":
        require(len({clean_id(j["id"]).casefold() for j in jobs})==len(jobs),"图号重复")
        print(json.dumps([prepare(j,base,args) for j in jobs],ensure_ascii=False,indent=2))
        return 0
    exe=engine.autocad()
    poppler("pdfinfo")
    poppler("pdftoppm")
    out=new_dir(args.out.resolve())
    (out/"logs").mkdir()
    print(out,flush=True)
    items=[]
    seen={"logs","report.json","校核记录.md"}
    failed=False
    for index,job in enumerate(jobs,1):
        rec=dict(id=str(job.get("id",f"#{index}")),status="失败",warnings=[])
        items.append(rec)
        try:
            ident=clean_id(job["id"]).casefold()
            require(ident not in seen,"图号或输出名重复")
            seen.add(ident)
            produce(job,base,args,exe,out,rec)
        except (ValueError,KeyError,TypeError,IndexError,OSError,ArithmeticError,subprocess.SubprocessError) as exc:
            rec["error"]=f"{type(exc).__name__} {exc}"
            failed=True
        print(rec["id"],rec["status"],rec.get("error",""),flush=True)
        summary(out,items)
    return int(failed)


if __name__=="__main__":
    try:
        sys.exit(main())
    except (ValueError,KeyError,TypeError,IndexError,OSError,ArithmeticError,subprocess.SubprocessError) as exc:
        sys.exit(f"{type(exc).__name__} {exc}")

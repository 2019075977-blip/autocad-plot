"""Headless AutoCAD 2019 for Windows, Simplified Chinese or English command prompts."""
import locale
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from draft import PAPERS, paper, require, ratio, q, real, number, pt
from checks import VERSIONS, scan


def autocad():
    if os.environ.get("ACCORECONSOLE"):
        exe=Path(os.environ["ACCORECONSOLE"])
        require(exe.is_file() and exe.name.lower()=="accoreconsole.exe","请核实 ACCORECONSOLE")
        return exe.resolve()
    if os.name=="nt":
        import winreg
        root=r"SOFTWARE\Autodesk\AutoCAD"
        def keys(key):
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,key) as handle:
                return [winreg.EnumKey(handle,i) for i in range(winreg.QueryInfoKey(handle)[0])]
        versions=sorted(keys(root),key=lambda name:(name=="R23.0",name),reverse=True)
        for ver in versions:
            for prod in keys(root+"\\"+ver):
                try:
                    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,"\\".join((root,ver,prod))) as sub:
                        exe=Path(winreg.QueryValueEx(sub,"AcadLocation")[0])/"accoreconsole.exe"
                    if exe.is_file():
                        return exe
                except OSError:
                    pass
    raise ValueError("未找到 AutoCAD Core Console，可用 ACCORECONSOLE 指定本机程序")


def seed():
    if os.environ.get("ACADISO_DWT"):
        template=Path(os.environ["ACADISO_DWT"])
        require(template.is_file() and template.suffix.lower()==".dwt","请核实 ACADISO_DWT")
        return template
    folder=Path(os.getenv("LOCALAPPDATA",""))/"Autodesk"
    files=list(folder.glob("AutoCAD */R*/*/Template/acadiso.dwt"))
    require(files,"找不到 acadiso.dwt，请用 template 指定本机毫米样板")
    return max(files,key=lambda f: ("AutoCAD 2019" in str(f),str(f)))


def copy_input(src, folder):
    require(src.suffix.lower() in (".dwg",".dwt",".dxf") and src.is_file(),f"输入文件不存在或格式不支持 {src}")
    work=folder/("input.dxf" if src.suffix.lower()==".dxf" else "input.dwg")
    shutil.copyfile(src,work)
    return work


def local(name):
    return f'(strcat (getvar "DWGPREFIX") "{name}")'


def save(version, dwg=True):
    require(version in VERSIONS, f"不支持该版本 {version}")
    lines=[]
    if dwg:
        lines.append(f'(command "_.SAVEAS" "_{version}" {local("result.dwg")})')
    lines.append(f'(command "_.DXFOUT" {local("result.dxf")} "_Version" "_{version}" "16")')
    return lines


def script(lines):
    return ['(setvar "CMDECHO" 1)','(setvar "BACKGROUNDPLOT" 0)','(setvar "OSMODE" 0)',
            r'(princ (strcat "\nAP_PSTYLE=" (itoa (getvar "PSTYLEMODE")) "\n"))',
            *lines, r'(progn (princ "\nAP_COMPLETED\n") (princ))','_.QUIT','_Y']


def run(exe, work, lines, language, timeout, log_path):
    scr=work.parent/"job.scr"
    encoding="cp936" if language=="zh-CN" else locale.getpreferredencoding(False)
    scr.write_text("\n".join(script(lines))+"\n",encoding=encoding)
    cmd=[str(exe),"/i",str(work),"/s",str(scr),"/l",language]
    try:
        result=subprocess.run(cmd,cwd=work.parent,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                              timeout=timeout,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    except subprocess.TimeoutExpired as exc:
        import json
        status={"completed":False,"timeout":timeout,
                "files":{p.name:p.stat().st_size for p in work.parent.iterdir() if p.is_file()}}
        log_path.with_suffix(".state.json").write_text(json.dumps(status,ensure_ascii=False),encoding="utf8")
        raise ValueError(f"AutoCAD 运行超过 {timeout} 秒，已停止此任务") from exc
    raw=result.stdout
    log=raw.decode("utf-16le" if b"\0" in raw[:100] else encoding,"replace").replace("\r","")
    log_path.write_text(log,encoding="utf-8")
    # Freeze an inventory before temporary CAD files are released, even on failure.
    import json
    evidence={"returncode":result.returncode,"completed":"\nAP_COMPLETED\n" in log,
              "files":{p.name:p.stat().st_size for p in work.parent.iterdir() if p.is_file()}}
    log_path.with_suffix(".state.json").write_text(json.dumps(evidence,ensure_ascii=False),encoding="utf8")
    if "Problem with setting up current profile" in log:
        raise ValueError("AutoCAD 无法加载当前用户配置，请在允许访问 AutoCAD 用户配置的本机会话运行")
    faults=re.findall(r"(?im)^(?:AP_FAILED_\w+|;\s*(?:error|错误)\s*[:：].*|.*(?:未知命令|unknown command|fatal error|致命错误).*)$", log)
    require(result.returncode==0 and "\nAP_COMPLETED\n" in log and not faults,
            f"AutoCAD 未正常完成，请查日志 {log_path.name} {' '.join(faults[:2])[:240]}")
    return log


def inspect(exe, source, dest, language, timeout, log, strict_dimensions=False):
    with tempfile.TemporaryDirectory(dir=dest,prefix="scan-") as tmp:
        src=copy_input(source,Path(tmp))
        original=None
        audits={}
        if strict_dimensions:
            from verify_dxf import layout_dimensions,read
            from dim_association import audit_document
            if src.suffix==".dxf":
                doc=read(src)
                audits["source"]=audit_document(doc)
                require(audits["source"]["status"]!="FAIL","原始 DXF 尺寸关联失效，先用 dim_association.py 复核")
                original=layout_dimensions(doc)
        txt=run(exe,src,save("2018",False),language,timeout,log)
        data=scan(src.parent/"result.dxf")
        if strict_dimensions:
            doc=read(src.parent/"result.dxf")
            audits["reopened"]=audit_document(doc)
            require(audits["reopened"]["status"]!="FAIL","重开后存在错误尺寸关联")
            data["association_checks"]=audits
            measured=layout_dimensions(doc)
            require(original is None or original==measured,"重开前后各布局的直接标注值不一致")
            require(sum(len(v) for v in measured.values())==data["entities"].get("DIMENSION",0),
                    "布局标注数量与扫描结果不符")
            data["verified_layout_dimensions"]=measured
        data["style_mode"]="ctb" if "\nAP_PSTYLE=1\n" in txt else "stb"
        return data


def saved_sheets(data, warnings):
    """Infer configured ISO paper layouts or a saved fixed model window only."""
    pages=[]
    for lay in data["layouts"]:
        if lay["order"]==0:
            continue
        if not lay["media"] or min(lay["mm"])<=0:
            warnings.append(f'布局 {lay["name"]} 未配置纸张，自动模式未输出此布局')
            continue
        pages.append(lay)
    if not pages:
        model=next(v for v in data["layouts"] if v["order"]==0)
        require(model["area"]==4 and model["media"], "未识别已配置的布局或模型窗口。请指定 sheets，预览可用 --model-fit")
        pages=[model]
    sheets=[]
    for layout in pages:
        w,h=layout["mm"]
        label=next((name for name,wh in PAPERS.items() if all(abs(a-b)<.6 for a,b in zip(wh,sorted([w,h])))),None)
        require(label and layout["units"]==1 and layout["rotation"] in (0,1),
                f'需显式指定图幅、方向和打印范围 {layout["name"]}')
        page=dict(layout=layout["name"],paper=label,orientation="landscape" if w>h else "portrait")
        if layout["style"]:
            page["style"]=layout["style"]
        if layout["order"]==0:
            require(layout["numerator"]>0 and layout["denominator"]>0, "模型比例不明")
            page.update(window=layout["window"],scale=f'{number(layout["numerator"])}:{number(layout["denominator"])}')
        else:
            require(layout["area"]==5 and math_close(layout["numerator"],layout["denominator"]),
                    f'布局 {layout["name"]} 未采用整布局等比打印，请明确指定 sheets')
        sheets.append(page)
    return sheets


def math_close(a,b):
    return abs(a-b)<1e-7


def plan(job,drawing,info,warnings,language):
    if drawing:
        require("sheets" not in job, "新图每个 job 一个图框，多张请拆为多个 job")
        sheets=[dict(layout="Model",scale=job.get("scale","1:1"),window=[0,0,drawing.w*drawing.k,drawing.h*drawing.k])]
    elif "sheets" in job:
        sheets=job["sheets"]
    elif "window" in job or job.get("scale")=="fit":
        sheets=[dict(layout="Model")]
    else:
        require(info is not None, "自动布局选择需预读图纸")
        sheets=saved_sheets(info,warnings)
        require(not set(job).intersection({"paper","orientation","scale"}),
                "需要覆盖原图图幅、方向或比例时请明确指定 sheets 或 window")
        if "style" in job:
            for page in sheets:
                page["style"]=job["style"]
    require(isinstance(sheets,list) and sheets,"未指定出图范围")
    result=[]
    for i,page in enumerate(sheets,1):
        require(isinstance(page,dict) and set(page)<={"layout","window","scale","style","paper","orientation"},
                f"未知页面参数 {page}")
        spec={**job,**page}
        layout=spec.get("layout","Model")
        require(isinstance(layout,str) and 0<len(layout)<=120, "布局名不能为空")
        if info:
            require(layout in [l["name"] for l in info["layouts"]], f"布局不存在 {layout}")
        model=layout.casefold()=="model"
        w,h=paper(spec)
        name=spec.get("paper","A3")
        a,b=(841,1189) if name=="A0" else (w,h)
        unit="毫米" if language=="zh-CN" else "MM"
        media=f"ISO full bleed {name} ({a:.2f} x {b:.2f} {unit})"
        mode=info["style_mode"] if info else "ctb"
        style=spec.get("style","monochrome."+mode)
        require(isinstance(style,str) and re.fullmatch(r"[\w .()\-]+\.(?:ctb|stb)",style,re.I) and ".." not in style, "仅接受已安装的 CTB/STB 文件名")
        if info:
            require(style.lower().endswith("."+mode),f"{layout} 需要 {mode.upper()} 类型样式")
        scale=spec.get("scale","1:1")
        rules=job.get("rules",{})
        require(name in rules.get("papers",[name]),f"图幅 {name} 不在项目允许范围")
        require(style in rules.get("styles",[style]),f"打印样式 {style} 不符合项目要求")
        if "scales" in rules:
            allowed=rules["scales"]
            require(scale in allowed or (scale!="fit" and any(math_close(ratio(scale),ratio(t)) for t in allowed if t!="fit")),
                    f"打印比例 {scale} 不在项目允许范围")
        window=spec.get("window")
        if model:
            if scale=="fit":
                require(window is None,"fit 仅用于全图预览，精确窗口需指定比例")
                area='"_E" "_F" "_C"'
                warnings.append("模型全图适配仅作预览，比例不固定")
            else:
                require(isinstance(window,list) and len(window)==4,"模型出图需四坐标 window 和固定比例")
                x,y,X,Y=map(real,window)
                k=ratio(scale)
                require(0<(X-x)/k<=w+.01 and 0<(Y-y)/k<=h+.01, "模型窗口反向或按此比例超出纸面")
                area=f'"_W" {pt([x,y])} {pt([X,Y])} {q(scale.replace(":","="))} "_C"'
            commands=['(setvar "TILEMODE" 1)']
            if not drawing:
                commands+=['(command "_.UCS" "_W")','(command "_.PLAN" "_W")']
            tail='"_A"'
        else:
            require(window is None and math_close(ratio(scale),1), "布局按纸面 1:1 输出，视口负责模型比例")
            commands=[f'(setvar "CTAB" {q(layout)})','(if (> (getvar "CVPORT") 1) (command "_.PSPACE"))']
            area='"_Layout" "1=1" "0,0"'
            tail='"_N" "_N" "_N"'
        filename=f"page{i:03d}.pdf"
        orient="_L" if w>h else "_P"
        keep="_Y" if drawing else "_N"
        # Never proceed without an active PDF device. A missing device/style is a failure.
        commands.extend([
            f'(if (/= (getvar "PSTYLEMODE") {int(style.lower().endswith(".ctb"))}) (princ "\\nAP_FAILED_STYLE\\n"))',
            f'(command "_.-PLOT" "_Y" "" "DWG To PDF.pc3" {q(media)})',
            f'(if (= 1 (logand 1 (getvar "CMDACTIVE"))) (command "_M" "{orient}" "_N" {area} "_Y" {q(style)} "_Y" {tail} {local(filename)} "{keep}" "_Y") (princ "\\nAP_FAILED_MEDIA\\n"))',
            '(if (= 1 (logand 1 (getvar "CMDACTIVE"))) (progn (command) (princ "\\nAP_FAILED_PLOT\\n")))'])
        result.append(dict(layout=layout,file=filename,size=[w,h],scale=scale,window=window,
                           paper=name,style=style,commands=commands))
    return result

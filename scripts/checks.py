"""Read back native ASCII DXF and the plotted PDF. No Python packages required."""
from collections import Counter
import math
from pathlib import Path
import re
import shutil
import subprocess

from draft import require, requested_holes, verify_circles

VERSIONS = {"2018":"AC1032", "2013":"AC1027", "2010":"AC1024", "2007":"AC1021"}


def records(path):
    # AutoCAD 2007 and newer ASCII DXF use UTF-8, including on Chinese Windows.
    with path.open(encoding="utf-8-sig",errors="strict") as fp:
        item=[]
        for code in fp:
            value=next(fp,None)
            require(value is not None,"DXF 组码对不完整")
            code=int(code)
            if code==0 and item:
                yield item
                item=[]
            item.append((code,value.rstrip("\r\n")))
        if item:
            yield item


def scan(path,circles=None):
    header, layers, layouts, dims, dependencies = {}, {}, [], [], []
    entities,counts=Counter(),Counter()
    overrides=0
    missing_measurement=False
    section=typ=""
    for row in records(path):
        d=dict(row)
        typ=d[0].strip()
        if typ=="SECTION":
            section=row[1][1].strip()
            if section=="HEADER":
                name=""
                for code,value in row:
                    if code==9:
                        name=value.strip()
                        header[name]={}
                    elif name:
                        header[name][code]=value.strip()
        elif typ=="ENDSEC":
            section=""
        elif typ=="LAYER" and section=="TABLES":
            layers[d[2]]={"color":int(d[62]),"weight":int(d.get(370,-3)),"style":d[6],"plot":int(d.get(290,1))}
        elif typ=="LAYOUT" and section=="OBJECTS":
            # The AcDbLayout name follows the AcDbPlotSettings name (both group 1).
            rotation=int(d.get(73,0))
            w,h=map(float,(d.get(44,0),d.get(45,0)))
            if rotation%2:
                w,h=h,w
            layouts.append(dict(name=d[1],order=int(d[71]),device=d.get(2,""),media=d.get(4,""),
                                mm=[w,h],rotation=rotation,style=d.get(7,""),area=int(d.get(74,-1)),
                                window=[float(d.get(i,0)) for i in (48,49,140,141)],
                                units=int(d.get(72,-1)),numerator=float(d.get(142,1)),denominator=float(d.get(143,1))))
        elif typ=="BLOCK" and int(d.get(70,0)) & 12:
            dependencies.append(d.get(1,d.get(2,"xref")))
        elif typ in ("IMAGEDEF","PDFDEFINITION","DGNDEFINITION","DWFDEFINITION"):
            dependencies.append(d.get(1,typ))
        elif section=="ENTITIES" and typ not in ("SEQEND","VERTEX"):
            tab=d.get(410,"Paper" if int(d.get(67,0)) else "Model")
            entities[typ]+=1
            counts[tab]+=1
            if (circles is not None and typ=="CIRCLE" and tab=="Model"
                and not int(d.get(67,0)) and abs(float(d.get(30,0)))<1e-6
                and float(d.get(230,1))==1):
                circles.append((d[8],float(d[10]),float(d[20]),2*float(d[40])))
            if typ=="DIMENSION":
                if 42 in d and float(d[42])!=-1:
                    dims.append(float(d[42]))
                else:
                    missing_measurement=True
                if d.get(1,"") not in ("","<>") and "<>" not in d[1]:
                    overrides+=1
    require(typ=="EOF" and header and layouts, "DXF 不完整或缺少布局")
    if missing_measurement:
        # Group 42 is optional. AutoCAD may store -1 until the first regeneration.
        import ezdxf
        document=ezdxf.readfile(str(path))
        dims=[]
        for layout in document.layouts:
            for e in layout.query("DIMENSION"):
                try:
                    dims.append(round(abs(float(e.get_measurement())),7))
                except (TypeError,ValueError,AttributeError):
                    raise ValueError(f"需单独核实的标注类型 {e.dimtype}，句柄 {e.dxf.handle}")
    def ext(key):
        pts=header.get(key,{})
        return [float(pts.get(i,0)) for i in (10,20)]
    return dict(version=header["$ACADVER"][1],units=int(header.get("$INSUNITS",{}).get(70,0)),
                extents=ext("$EXTMIN")+ext("$EXTMAX"),entities=dict(entities),by_space=dict(counts),
                layers=layers,layouts=sorted(layouts,key=lambda x:x["order"]),measurements=dims,
                literal_dimensions=overrides,external_files=sorted(set(dependencies)))


def check_cad(folder, version, drawing, job, warnings):
    with (folder/"result.dwg").open("rb") as f:
        require(f.read(6)==VERSIONS[version].encode("ascii"),"DWG 文件头或版本不符")
    circles=[]
    data=scan(folder/"result.dxf",circles)
    verify_circles(circles,requested_holes(job))
    require(data["version"]==VERSIONS[version],"DXF 文件版本不符")
    require(data["entities"], "图纸没有可用实体")
    rules=job.get("rules",{})
    require("units" not in rules or data["units"]==rules["units"],"模型单位不符合项目要求")
    require(data["entities"].get("DIMENSION",0)>=rules.get("min_dimensions",0),"标注数量不足")
    require(not rules.get("no_literal_dims") or not data["literal_dimensions"],"项目禁止固定或隐藏标注值")
    require(not rules.get("no_external") or not data["external_files"],"项目禁止外部参照")
    if data["literal_dimensions"]:
        warnings.append(f'有 {data["literal_dimensions"]} 个标注使用了固定或隐藏文字，需对照实测值')
    if data["external_files"]:
        warnings.append("含外部参照，须核对加载状态，交付时一并打包所需文件")
    if data["units"]!=4:
        warnings.append(f'图形 INSUNITS={data["units"]}，不是毫米或未设置，核对打印比例')
    if drawing:
        verify_circles(circles,drawing.circles)
        data["matched_circles"]=len(drawing.circles)
        require(data["units"]==4, "新图单位不是毫米")
        for name,aci,lw,lt in drawing.specs.values():
            actual=data["layers"].get(name)
            require(actual and (actual["color"],actual["weight"],actual["style"].upper(),actual["plot"])
                    ==(aci,lw,lt.upper(),1), f"图层配置不一致 {name} {actual}")
        missing=drawing.counts-Counter(data["entities"])
        require(not missing, f"缺少图元 {dict(missing)}")
        expected=sorted(drawing.measures)
        measured=sorted(data["measurements"])
        if job.get("template"):
            for v in expected:
                found=next((x for x in measured if math.isclose(x,v,abs_tol=1e-6)),None)
                require(found is not None, f"样板图中未找到预期标注 {v}")
                measured.remove(found)
        else:
            require(len(expected)==len(measured) and all(math.isclose(a,b,abs_tol=1e-6)
                    for a,b in zip(expected,measured)), f"标注实测值不符，预期 {expected}，读回 {measured}")
        x,y,X,Y=(v/drawing.k for v in data["extents"])
        require(min(x,y)>=-.05 and X<=drawing.w+.05 and Y<=drawing.h+.05,"图元外包范围超出纸面")
        if job.get("frame",True):
            pad=5 if max(drawing.w,drawing.h)<=594 else 10
            require(x>=24.95 and y>=pad-.05 and X<=drawing.w-pad+.05 and Y<=drawing.h-pad+.05, "图元超出内框")
        model=next(row for row in data["layouts"] if row["order"]==0)
        require(model["area"]==4 and model["units"]==1 and model["numerator"]>0 and
                math.isclose(model["denominator"]/model["numerator"],drawing.k,rel_tol=1e-7),
                "保存到 DWG/DXF 的打印窗口或比例未生效")
    for name,limits in job.get("required_layers",{}).items():
        layer=data["layers"].get(name)
        require(layer is not None and isinstance(limits,dict) and all(layer.get(k)==v for k,v in limits.items()),
                f"项目图层要求未满足 {name} {limits}")
    return data


def poppler(tool):
    path=shutil.which(tool)
    if not path:
        folder=Path.home()/".cache/codex-runtimes/codex-primary-runtime/dependencies/native/poppler/Library/bin"
        path=folder/(tool+".exe")
    require(Path(path).is_file(),f"找不到 {tool}，需安装 Poppler 或使用 Codex 运行环境")
    return str(path)


def pdf(path, size, framed, warnings):
    def run(tool,*options):
        result=subprocess.run([poppler(tool),*options,str(path)],capture_output=True,timeout=120)
        require(result.returncode==0, f"{tool} 无法解析 {path.name}")
        return result.stdout
    info=run("pdfinfo","-box").decode("utf-8","replace")
    match=re.search(r"Page size:\s*([\d.]+)\s*x\s*([\d.]+)",info)
    rot=re.search(r"Page rot:\s*(\d+)",info)
    require(match and re.search(r"Pages:\s*1\b",info), "PDF 页数或页面信息异常")
    mm=[round(float(x)*25.4/72,3) for x in match.groups()]
    if rot and int(rot[1])%180:
        mm.reverse()
    require(all(abs(x-y)<.55 for x,y in zip(mm,size)), f"PDF 图幅 {mm} 与目标 {size} 不一致")
    img=run("pdftoppm","-gray","-scale-to","2000","-singlefile")
    m=re.match(rb"P5\s+(\d+)\s+(\d+)\s+255\r?\n",img)
    require(m,"PDF 渲染失败")
    w,h=map(int,m.groups())
    img=img[m.end():]
    require(w*h==len(img),"渲染像素数量异常")
    lo,top,hi,bottom=w,h,-1,-1
    ink=0
    binary=img.translate(bytes(1 if t<235 else 0 for t in range(256)))
    for y in range(h):
        row=binary[w*y:w*(y+1)]
        a=row.find(b"\x01")
        if a>=0:
            lo,top,hi,bottom=min(lo,a),min(top,y),max(hi,row.rfind(b"\x01")),y
            ink+=row.count(b"\x01")
    require(ink>25 and hi>lo and bottom>top, f"PDF 疑似空白 {path.name}")
    margins=[round(pos*mm[i%2]/(w,h)[i%2],2) for i,pos in enumerate((lo,h-1-bottom,w-1-hi,top))]
    if framed:
        pad=5 if max(size)<=594 else 10
        tolerance=.85+max(size)/2000
        require(all(abs(a-b)<tolerance for a,b in zip(margins,[25,pad,pad,pad])),
                f"图框边距或打印比例异常，左下右上实测 {margins}")
    elif min(margins)<.4:
        warnings.append(f"页面墨迹接近裁切边，请核对 {path.name}")
    return dict(page_mm=mm,ink_margins_mm=margins,ink_pixels=ink)

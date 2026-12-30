"""Verify a specific AutoCAD generation with a private DXF, DWG and reopened DXF."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import engine
from gb_plate import generate, oracle
from verify_dxf import ensure

RELEASES = {"2019":"23.0","2025":"25.0"}


def locate(year):
    import winreg
    root = "SOFTWARE\\Autodesk\\AutoCAD\\R"+RELEASES[year]
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,root) as key:
            for i in range(winreg.QueryInfoKey(key)[0]):
                with winreg.OpenKey(key,winreg.EnumKey(key,i)) as product:
                    try:
                        path=Path(winreg.QueryValueEx(product,"AcadLocation")[0])/"accoreconsole.exe"
                    except FileNotFoundError:
                        continue
                    if path.is_file():
                        return path
    except FileNotFoundError:
        pass
    return None


def test(year,out,exe,language):
    out.mkdir(parents=True,exist_ok=False)
    if exe is None:
        return dict(year=year,status="SKIP_HOST_NOT_FOUND")
    ensure(exe.is_file() and exe.name.lower()=="accoreconsole.exe","需要已核实的 AutoCAD Core Console")
    src=out/"C06.dxf"
    generate().saveas(src)
    original=hashlib.sha256(src.read_bytes()).hexdigest()
    oracle(src)
    log_versions=[]
    for n in (1,2):
        stage=out/f"stage-{n}"
        stage.mkdir()
        cp=engine.copy_input(src if n==1 else out/"stage-1/result.dwg", stage)
        commands=[r'(princ (strcat "\nQA_VERSION=" (getvar "ACADVER") "\n"))']
        log=engine.run(exe,cp,commands+engine.save("2018",n==1),language,150,out/f"host-{n}.log")
        match=re.search(r"(?m)^QA_VERSION=([0-9]+\.[0-9]+)",log)
        ensure(match and match[1]==RELEASES[year],"宿主实际版本与要求不符")
        log_versions.append(match[1])
        record=oracle(stage/"result.dxf")
    ensure(hashlib.sha256(src.read_bytes()).hexdigest()==original,"源 DXF 发生变化")
    return dict(year=year,status="PASS",host_reads=log_versions,dwg_reopened=True,
                dimensions=record["dimensions"],frame=record["frame"],source_unchanged=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("year",choices=RELEASES)
    parser.add_argument("out",type=Path)
    parser.add_argument("--exe",type=Path)
    parser.add_argument("--language",default="zh-CN",choices=("zh-CN","en-US"))
    opts=parser.parse_args()
    result=test(opts.year,opts.out.resolve(),opts.exe or locate(opts.year),opts.language)
    with (opts.out/"result.json").open("x",encoding="utf8") as stream:
        json.dump(result,stream,ensure_ascii=False,indent=2)
    print(result)
    raise SystemExit(0 if result["status"]=="PASS" else 2)

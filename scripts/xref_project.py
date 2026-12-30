"""Check an authorized relative DWG attachment graph on a relocated working copy."""
import argparse
import hashlib
import json
import math
from pathlib import Path, PureWindowsPath
import re
import shutil

import ezdxf
from ezdxf import xref

import engine
from verify_dxf import ensure, layout_dimensions, read


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def save_json(path, data):
    with path.open("x", encoding="utf8") as stream:
        json.dump(data, stream, indent=2, ensure_ascii=False, allow_nan=False)


def unique_keys(pairs):
    ensure(len(pairs) == len(dict(pairs)), "清单含重复字段")
    return dict(pairs)


def check_name(name):
    ensure(isinstance(name, str) and name and "\\" not in name, "项目路径须使用正斜杠")
    for part in name.split("/"):
        ensure(re.fullmatch(r"[\w .()-]+", part) and part.strip(" .") == part
               and not PureWindowsPath(part).is_reserved(), "路径越界、绝对路径或非法文件名")
    ensure(name.lower().endswith(".dwg"), "仅接受 DWG 文件")
    ensure(Path(name).name.lower() != "result.dwg", "保留文件名 result.dwg")


def snapshot(base, rows):
    result = {}
    for name in rows:
        check_name(name)
        path = base / name
        ensure(path.resolve() == path and path.is_file(), f"缺少外参或路径重定向 {name}")
        result[name] = digest(path)
    return result


def validate(base, spec):
    rows = spec["files"]
    ensure(isinstance(rows, dict) and 1 <= len(rows) <= 100, "需要 1 至 100 个受控 DWG")
    names = set()
    aliases = set()
    children = {}
    for name, row in rows.items():
        check_name(name)
        basename = Path(name).name.casefold()
        ensure(basename not in names, "跨目录同名 DWG 存在搜索歧义")
        names.add(basename)
        ensure(re.fullmatch(r"[a-f0-9]{64}", row["sha256"]), "需提供源文件 SHA-256")
        ensure(isinstance(row["dimensions"], list)
               and all(type(n) in (int, float) and math.isfinite(n) and n > 0
                       for n in row["dimensions"]), "需指定所有直接标注读数")
        edges = row["attachments"]
        ensure(isinstance(edges, dict), "缺少附着清单")
        children[name] = set()
        for alias, edge in edges.items():
            ensure(re.fullmatch(r"[\w-]+", alias) and alias.casefold() not in aliases,
                   "项目中外参名重复或非法")
            aliases.add(alias.casefold())
            ensure(edge["file"] in rows, "外参未列入授权清单")
            ensure(len(edge["xyz"]) == 3 and all(type(n) in (int, float) and math.isfinite(n)
                                                for n in edge["xyz"]), "插入点不合法")
            children[name].add(edge["file"])
    closures = {}

    def visit(name, active):
        ensure(name not in active, "外参循环")
        if name not in closures:
            found = dict(rows[name]["attachments"])
            for child in children[name]:
                found.update(visit(child, active | {name}))
            closures[name] = found
        return closures[name]

    ensure(spec["main"] in rows, "主图未列入授权清单")
    visit(spec["main"], set())
    ensure(len(closures) == len(rows), "发现与主图无关的文件")
    ensure(snapshot(base, rows) == {n: row["sha256"] for n, row in rows.items()},
           "项目文件与授权清单的摘要不符")
    return closures


# Query only the block table. No project name, drawing data or path enters the script.
PROBE = [
    '(setq xr (tblnext "BLOCK" T))',
    r'(while xr (if (assoc 1 xr) (progn (princ "\nAP_REF|")(princ (cdr (assoc 2 xr)))'
    r'(princ "|")(princ (cdr (assoc 70 xr)))(princ "|")(princ (cdr (assoc 1 xr)))'
    r'(princ "\n"))) (setq xr (tblnext "BLOCK")))',
]


def references(log, base, drawing, expected):
    hits = re.findall(r"(?m)^AP_REF\|([^|]+)\|(\d+)\|([^\n]*)$", log)
    ensure(len(hits) == len(expected) and {h[0] for h in hits} == set(expected),
           "宿主外参表与获准的嵌套依赖不符")
    summary = {}
    for alias, value, stored in hits:
        flags = int(value)
        ensure(flags & 4 and flags & 32 and not flags & 8, "未解析、未附着或覆盖型外参")
        ensure(not PureWindowsPath(stored).anchor and ":" not in stored, "外参须使用相对路径")
        path = base / expected[alias]["file"]
        ensure((drawing.parent / stored).resolve() == path, "块表中的路径与副本不符")
        pattern = rf'(?im)^"{re.escape(alias)}"\s*(?:已加载|loaded)\s*[:：]\s*([^\n]+)$'
        locations = re.findall(pattern, log)
        ensure(len(locations) == 1 and Path(locations[0].strip()).resolve() == path,
               f"未确认宿主从批准的副本路径加载 {alias}")
        summary[alias] = {"file": expected[alias]["file"], "flags": flags, "loaded_from_copy": True}
    return summary


def inspect_one(exe, base, name, row, expected, logs, serial):
    path = base / name
    log = engine.run(exe, path, PROBE + engine.save("2018", False), "zh-CN", 180,
                     logs / f"scan-{serial}.log")
    refs = references(log, base, path, expected)
    exported = path.parent / "result.dxf"
    # A resolved xref's block definition can be omitted from DXFOUT. Inspect raw INSERTs
    # before any ezdxf repair. The DWG block table and exact host paths are authoritative.
    doc = ezdxf.readfile(exported) if expected else read(exported)
    ensure(doc.units == 4, "仅处理毫米项目")
    values = sorted(v for dims in layout_dimensions(doc).values() for v in dims)
    ensure(values == sorted(row["dimensions"]), "直接标注与项目验收读数不符")
    inserts = list(doc.modelspace().query("INSERT"))
    count = len(doc.modelspace())
    ensure(count > 0, "空模型")
    for alias, edge in row["attachments"].items():
        found = [e for e in inserts if e.dxf.name == alias]
        ensure(len(found) == 1, "直接外参插入次数不符")
        attr = found[0].dxf
        ensure(math.dist(attr.insert, edge["xyz"]) < 1e-6 and
               all(abs(attr.get(key, 1) - 1) < 1e-9 for key in ("xscale", "yscale", "zscale"))
               and abs(attr.get("rotation", 0)) < 1e-9 and
               math.dist(attr.get("extrusion", (0, 0, 1)), (0, 0, 1)) < 1e-9,
               "外参插入点、比例或方向发生变化")
    exported.rename(logs / f"scan-{serial}.dxf")
    return {"direct": sorted(row["attachments"]), "resolved": refs, "dimensions": values,
            "model_entities": count, "units": "mm"}


def verify(manifest, dest):
    manifest = manifest.resolve(strict=True)
    base = manifest.parent
    dest = dest.resolve()
    ensure(not dest.is_relative_to(base), "工作副本必须位于源项目之外")
    contents = manifest.read_bytes()
    manifest_sha = hashlib.sha256(contents).hexdigest()
    spec = json.loads(contents.decode("utf-8-sig"), object_pairs_hook=unique_keys)
    closures = validate(base, spec)
    rows = spec["files"]
    initial = {name: row["sha256"] for name, row in rows.items()}
    dest.mkdir(parents=True, exist_ok=False)
    working = dest / "work"
    backup = dest / "backup"
    logs = dest / "readback"
    logs.mkdir()
    status = {"state": "HOLD", "files": initial, "manifest_sha256": manifest_sha,
              "main": spec["main"], "drawings": {}}
    try:
        for tree in [backup, working]:
            for name in rows:
                target = tree / name
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(base / name, target)
            ensure(snapshot(tree, rows) == initial, "备份或工作副本摘要错误")
        (backup / "project.json").write_bytes(contents)
        ensure(digest(backup / "project.json") == manifest_sha, "清单备份错误")
        exe = engine.autocad()
        for index, name in enumerate(closures):
            status["drawings"][name] = inspect_one(exe, working, name, rows[name],
                                                  closures[name], logs, index)
    finally:
        for title, tree in [("source", base), ("backup", backup), ("work", working)]:
            try:
                status[title + "_unchanged"] = snapshot(tree, rows) == initial
            except (OSError, ValueError):
                status[title + "_unchanged"] = False
        status["manifest_unchanged"] = all(f.is_file() and digest(f) == manifest_sha
                                           for f in [manifest, backup / "project.json"])
        save_json(dest / "snapshot.json", status)
    ensure(all(status[k + "_unchanged"] for k in ["source", "backup", "work", "manifest"]),
           "文件摘要发生变化，检查 snapshot.json")
    status["state"] = "CHECKED_ATTACHMENTS_ONLY"
    save_json(dest / "report.json", status)
    return status


def demo(source, dest):
    """Create a reproducible P-100 review drawing set from three known sheet copies."""
    source = source.resolve(strict=True)
    dest = dest.resolve()
    ensure(not dest.is_relative_to(source), "示例工作目录必须位于源图之外")
    dest.mkdir(parents=True, exist_ok=False)
    project = dest / "project"
    sheets = project / "sheets"
    sheets.mkdir(parents=True)
    rows = {}
    expected = {"P-100": [400, 562, 600], "P-004": [9, 12, 112, 134, 162, 162, 400, 600],
                "P-005": [9, 10, 10, 18, 36, 70, 96]}
    originals = {f"{key}/{key}.dwg": {} for key in expected}
    before = snapshot(source, originals)
    for key, values in expected.items():
        f = sheets / (key + ".dwg")
        shutil.copyfile(source / key / f.name, f)
        ensure(digest(f) == before[f"{key}/{key}.dwg"], "示例图纸副本与源件不符")
        rows["sheets/" + f.name] = dict(sha256=digest(f), dimensions=values, attachments={})
    exe = engine.autocad()
    for name, paths in [
        ("units/DETAILS.dwg", [("TABLE", "sheets/P-004.dwg"), ("PUSHER", "sheets/P-005.dwg")]),
        ("P100-REVIEW.dwg", [("ASSEMBLY", "sheets/P-100.dwg"), ("DETAILS", "units/DETAILS.dwg")]),
    ]:
        dwg = project / name
        dwg.parent.mkdir(parents=True, exist_ok=True)
        doc = ezdxf.new("R2018", units=4)
        doc.modelspace().add_line((-10, 0), (0, 0))
        edges = {}
        for i, (alias, target) in enumerate(paths):
            position = [i * 600, 0, 0]
            prefix = "..\\" if dwg.parent != project else ".\\"
            xref.attach(doc, block_name=alias, filename=prefix + target.replace("/", "\\"),
                        insert=position)
            edges[alias] = dict(file=target, xyz=position)
        seed = dwg.with_suffix(".dxf")
        doc.saveas(seed)
        engine.run(exe, seed, engine.save("2018"), "zh-CN", 180, dest / (dwg.stem + ".log"))
        (dwg.parent / "result.dwg").rename(dwg)
        rows[name] = dict(sha256=digest(dwg), dimensions=[], attachments=edges)
    manifest = project / "project.json"
    save_json(manifest, {"main": "P100-REVIEW.dwg", "files": rows})
    report = verify(manifest, dest / "relocated")
    ensure(snapshot(source, originals) == before, "P-100 源图摘要发生变化")
    report["original_drawing_sha256"] = before
    report["originals_unchanged"] = True
    save_json(dest / "demo.json", report)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="核对受控 DWG 项目相对附着与副本摘要")
    parser.add_argument("action", choices=["verify", "demo"])
    parser.add_argument("source", type=Path, help="project.json，或 demo 模式的 P-100 二维工程图目录")
    parser.add_argument("dest", type=Path, help="全新工作目录，须位于源目录之外")
    args = parser.parse_args()
    result = (verify if args.action == "verify" else demo)(args.source, args.dest)
    print(result["state"], len(result["drawings"]), args.dest)

"""Offline regressions for project preflight and the host readback checks."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import xref_project as xr


class XrefProject(unittest.TestCase):
    def setUp(self):
        space = tempfile.TemporaryDirectory()
        self.addCleanup(space.cleanup)
        self.root = Path(space.name).resolve() / "source"
        self.root.mkdir()
        self.dest = self.root.parent / "audit"
        self.spec = {"main": "MAIN.dwg", "files": {}}
        for name in ["MAIN.dwg", "unit/A.dwg", "parts/B.dwg"]:
            path = self.root / name
            path.parent.mkdir(exist_ok=True)
            path.write_text(name, encoding="utf8")
            self.spec["files"][name] = dict(sha256=xr.digest(path), dimensions=[], attachments={})
        self.attach("MAIN.dwg", "A", "unit/A.dwg")
        self.attach("unit/A.dwg", "B", "parts/B.dwg")
        self.manifest = self.root / "project.json"
        xr.save_json(self.manifest, self.spec)

    def attach(self, parent, name, target):
        self.spec["files"][parent]["attachments"][name] = dict(file=target, xyz=[0, 0, 0])

    def test_valid_graph_and_conflicting_output(self):
        self.assertEqual(set(xr.validate(self.root, self.spec)["MAIN.dwg"]), {"A", "B"})
        self.dest.mkdir()
        with self.assertRaises(FileExistsError):
            xr.verify(self.manifest, self.dest)
        with self.assertRaises(ValueError):
            xr.verify(self.manifest, self.root / "audit")

    def test_reject_missing_and_changed(self):
        (self.root / "parts/B.dwg").write_text("substituted", encoding="utf8")
        with self.assertRaisesRegex(ValueError, "摘要"):
            xr.verify(self.manifest, self.dest)
        self.assertFalse(self.dest.exists())
        with self.assertRaisesRegex(ValueError, "缺少"):
            xr.snapshot(self.root, ["missing.dwg"])

    def test_cycle(self):
        self.attach("parts/B.dwg", "ROOT", "MAIN.dwg")
        with self.assertRaisesRegex(ValueError, "循环"):
            xr.validate(self.root, self.spec)

    def test_boundaries(self):
        for name in ["../outside.dwg", "/root.dwg", "C:/path/x.dwg", "part/../C.dwg",
                     r"\\host\outside.dwg", "aux.dwg", "a.pdf", "file.dwg:copy"]:
            with self.subTest(name=name), self.assertRaises(ValueError):
                xr.check_name(name)
        with self.assertRaisesRegex(ValueError, "重复"):
            json.loads('{"x":1,"x":2}', object_pairs_hook=xr.unique_keys)

    def test_duplicate(self):
        self.spec["files"]["other/b.DWG"] = self.spec["files"]["parts/B.dwg"]
        with self.assertRaisesRegex(ValueError, "同名"):
            xr.validate(self.root, self.spec)

    def test_host_path_and_flags(self):
        host = self.root / "MAIN.dwg"
        edges = self.spec["files"]["MAIN.dwg"]["attachments"]
        line = 'AP_REF|A|52|unit/A.dwg\n"A" 已加载:' + str(self.root / "unit/A.dwg")
        self.assertTrue(xr.references(line, self.root, host, edges)["A"]["loaded_from_copy"])
        for bad in [line.replace("|52|", "|20|"), line.replace("|52|", "|60|"),
                    line.replace("unit/A.dwg", "../unit/A.dwg"),
                    line.replace("已加载:" + str(self.root), "已加载:" + str(self.dest))]:
            with self.assertRaises(ValueError):
                xr.references(bad, self.root, host, edges)

    def test_no_pass_on_host_failure(self):
        with patch.object(xr.engine, "autocad", side_effect=ValueError("unavailable")):
            with self.assertRaisesRegex(ValueError, "unavailable"):
                xr.verify(self.manifest, self.dest)
        status = json.loads((self.dest / "snapshot.json").read_text(encoding="utf8"))
        self.assertEqual("HOLD", status["state"])
        for label in ["source", "backup", "work", "manifest"]:
            self.assertTrue(status[label + "_unchanged"])
        self.assertFalse((self.dest / "report.json").exists())


if __name__ == "__main__":
    unittest.main()

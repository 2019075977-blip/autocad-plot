"""Offline checks. These never launch AutoCAD or read a user's drawing."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from cad import prepare, clean_id, load_job, new_dir


def example(name):
    return load_job(ROOT / "assets" / (name + ".json"))[0]


def plan(job, base=ROOT):
    return prepare(job, base, SimpleNamespace(language="zh-CN"))


class OfflineJobs(unittest.TestCase):
    def test_flange(self):
        out = plan(example("flange"))
        self.assertEqual(out["entities"]["CIRCLE"], 9)
        self.assertEqual(out["entities"]["HATCH"], 4)
        self.assertEqual(out["dimensions"], [14, 20, 60, 120, 160])
        self.assertEqual(out["pages"][0]["size"], [420, 297])

    def test_tutorial_variant(self):
        job = example("flange")
        job["flange"].update(outer_d=150, bore_d=50, pitch_d=112, hole_d=12, count=8, thickness=16)
        self.assertEqual(plan(job)["dimensions"], [12, 16, 50, 112, 150])

    def test_portrait_grid(self):
        page = plan(example("grid"))["pages"][0]
        self.assertEqual(page["window"], [0, 0, 21000, 29700])
        self.assertEqual(page["size"], [210, 297])

    def test_holes_and_positions(self):
        for i in range(1,5):
            job = example("plate")
            job["entities"][i][-1] = 8
            with self.assertRaises(ValueError):
                plan(job)
        job = example("plate")
        job["entities"][1][2][1] += 2
        with self.assertRaises(ValueError):
            plan(job)

    def test_intersecting_holes(self):
        job = example("flange")
        job["flange"]["pitch_d"] = 151
        with self.assertRaises(ValueError):
            plan(job)

    def test_scale_and_line_weight(self):
        for field, value in [("scales", ["1:2"]), ("line_ratio", 3), ("min_dimensions",6)]:
            job = example("flange")
            job["rules"][field] = value
            with self.assertRaises(ValueError):
                plan(job)

    def test_two_windows(self):
        with tempfile.TemporaryDirectory() as name:
            base = Path(name)
            (base / "sample.dwg").touch()
            job = {"id":"W1", "source":"sample.dwg","sheets":[
                {"layout":"Model","scale":"1:2","window":[0,0,840,594]},
                {"layout":"Model","scale":"1:2","window":[840,0,1680,594]}]}
            self.assertEqual(len(plan(job,base)["pages"]),2)
            job["sheets"][1]["window"][2] += 20
            with self.assertRaises(ValueError):
                plan(job,base)

    def test_existing_output_and_input_names(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name) / "jobs"
            self.assertNotEqual(new_dir(folder), new_dir(folder))
        for s in ("..", "../unrelated", "CON", "bad\nname"):
            with self.assertRaises(ValueError):
                clean_id(s)


if __name__ == "__main__":
    unittest.main()

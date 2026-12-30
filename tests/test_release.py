import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import api_runner
from gb_plate import generate,oracle
from dxf_ops import process
from verify_dxf import check,layout_dimensions,read
from cad_bom import extract
from fit import limits
from laser import run

def data(filename):
    return json.loads((ROOT/"assets"/filename).read_text(encoding="utf8"))


class Release(unittest.TestCase):
    def setUp(self):
        storage=tempfile.TemporaryDirectory()
        self.addCleanup(storage.cleanup)
        self.dest=Path(storage.name)

    def test_native_control_frame(self):
        file=self.dest/"part.dxf"
        generate().saveas(file)
        self.assertEqual(oracle(file)["hatch_area_mm2"],2496)

    def test_fake_dimensions(self):
        d=generate()
        e=d.modelspace().query("DIMENSION")[0]
        e.dxf.text="160"
        with self.assertRaises(ValueError):check(d)

    def test_complete_display(self):
        doc=generate()
        dim=doc.modelspace().query("DIMENSION")[0]
        label=dim.get_geometry_block().query("MTEXT")[0]
        self.assertAlmostEqual(dim.get_measurement(),160)
        for n,text in enumerate(["-160","999 160","1600 / 160","160±3","160.001","Ø160"]):
            with self.subTest(text=text):
                label.text=text
                path=self.dest/f"tamper-{n}.dxf"
                doc.saveas(path)
                with self.assertRaises(ValueError):
                    oracle(path)

    def test_tolerance_and_paper_space(self):
        doc=generate()
        dim=doc.modelspace().query("DIMENSION")[0]
        style=dim.override()
        style.set_tolerance(upper=.1,lower=.1,dec=3)
        style.render()
        check(doc)
        dim.get_geometry_block().query("MTEXT")[0].text="160±0.2"
        with self.assertRaises(ValueError):
            check(doc)
        doc=generate()
        tab=doc.layouts.new("Review")
        metric_style=doc.modelspace().query("DIMENSION")[0].dxf.dimstyle
        tab.add_linear_dim(base=(0,10),p1=(0,0),p2=(25,0),dimstyle=metric_style).render()
        self.assertEqual(layout_dimensions(doc)["Review"],[25])
        paper=tab.query("DIMENSION")[0]
        paper.get_geometry_block().query("MTEXT")[0].text="500 25"
        path=self.dest/"layout.dxf"
        doc.saveas(path)
        with self.assertRaises(ValueError):
            layout_dimensions(read(path))

    def test_detached_witness(self):
        d=generate()
        e=d.modelspace().query("DIMENSION")[0]
        e.dxf.defpoint2=(877,346,0)
        e.dxf.defpoint3=(1037,346,0)
        with self.assertRaises(ValueError):check(d)

    def test_radial(self):
        r=process(ROOT/"assets/radial.json",self.dest/"ok.dxf")
        self.assertEqual(r["dimensions"],[16,20])
        for i in (2,3):
            bad=data("radial.json")
            bad["entities"][i][4][0]+=1
            src=self.dest/"test.json"
            src.write_text(json.dumps(bad))
            with self.assertRaises(ValueError):process(src,self.dest/"bad.dxf")

    def test_bom(self):
        path=self.dest/"sample.dxf"
        process(ROOT/"assets/bom-blocks.json",path)
        r=extract(path,self.dest/"csv",["ITEM"])
        self.assertEqual(r["quantity"],7)
        for field in ("qty","spec","unit","revision"):
            doc=json.loads(
                (self.dest/"csv/CAD-BOM.json").read_text(encoding="utf8"))
            doc["rows"][0][field]=123 if field=="qty" else "OTHER"
            ref=self.dest/"wrong.json"
            ref.write_text(json.dumps(doc))
            with self.assertRaises(ValueError):extract(path,self.dest/field,["ITEM"],compare=ref)

    def test_laser(self):
        r=run(data("laser.json"),"nest",self.dest/"nest")
        self.assertEqual([r["blanks"],r["holes"],r["closed_paths"]],[14,44,58])
        blank=run(data("cover.json"),"unfold",self.dest/"cover")
        self.assertAlmostEqual(blank["flat_mm"][1],452.79645943)

    def test_fit_band(self):
        table=data("fit-table.json")
        self.assertEqual(limits(32,"H7/g6",table)["gap_mm"],[.009,.05])
        with self.assertRaises(ValueError):limits(30,"H7/g6",table)

    def test_payload_changed(self):
        job=self.dest/"work"
        plan=api_runner.prepare(ROOT/"templates/request.json",job)
        api_runner.validate(job)
        (job/plan["code"]).write_text("raise SystemExit(99)")
        with self.assertRaises(ValueError):api_runner.validate(job)
        self.assertFalse((job/"attempt.json").exists())


if __name__=="__main__":
    unittest.main()

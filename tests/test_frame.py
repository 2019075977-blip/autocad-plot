import json
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from frame_audit import inspect_frame
from gb_plate import generate


class FrameTest(unittest.TestCase):
    def setUp(self):
        self.doc=generate()
        self.frame=json.loads((ROOT/"assets/c06-frame.json").read_text(encoding="utf8"))
        self.values=self.frame["examples"]["C06-160"]

    def audit(self,reference=None):
        return inspect_frame(self.doc,self.frame,self.values,reference)

    def test_template_pending(self):
        info=self.audit()
        self.assertEqual((info["segments"],info["cells"]),(18,12))
        self.assertEqual(info["authority"],"PENDING")
        self.assertEqual(info["release"],"HOLD")

    def test_wrong_geometry(self):
        self.doc.modelspace().query('LINE[layer=="BORDER"]')[0].translate(0,1,0)
        with self.assertRaises(ValueError):
            self.audit()

    def test_forged_or_missing_cell(self):
        labels=self.doc.modelspace().query("TEXT")
        item=next(x for x in labels if x.dxf.text=="1:1")
        item.dxf.text="1:2"
        with self.assertRaises(ValueError):
            self.audit()
        item.dxf.text="1:1"
        item.dxf.invisible=1
        with self.assertRaises(ValueError):
            self.audit()

    def test_invalid_reference(self):
        with self.assertRaises(ValueError):
            self.audit(dict(template=self.frame["id"],profile_sha256="0"*64))

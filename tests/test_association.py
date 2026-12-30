"""DXF-only G05 checks. Fixtures use no customer data or commercial applications."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import ezdxf
from ezdxf.entities import factory
from ezdxf.lldxf.extendedtags import ExtendedTags

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from dim_association import audit_document, inspect_file


def sample():
    return ezdxf.new("R2018", setup=True, units=4)


def dimension(layout, origin=0, end=20):
    style = layout.add_linear_dim(
        base=(origin, 8), p1=(origin, 0), p2=(end, 0),
        override={"dimrnd": 0, "dimdec": 3, "dimlfac": 1, "dimalt": 0})
    style.render()
    return style.dimension


def fixture(doc, dimension, line, pointer=None, mask=3, mode=1, reactor=True):
    """A synthetic tag fixture for the parser. Host behavior is tested separately."""
    ext = dimension.new_extension_dict()
    h = doc.entitydb.next_handle()
    pairs = [(0, "DIMASSOC"), (5, h), (330, ext.handle), (100, "AcDbDimAssoc"),
             (330, dimension.dxf.handle), (90, mask), (70, 0)]
    pairs += [(1, "AcDbOsnapPointRef"), (72, mode), (331, pointer or line.dxf.handle)] * 2
    text = "".join(f"{code}\n{value}\n" for code, value in pairs)
    obj = factory.load(ExtendedTags.from_text(text), doc)
    doc.entitydb.add(obj)
    doc.objects.add_object(obj)
    ext["ACAD_DIMASSOC"] = obj
    dimension.set_reactors([h])
    if reactor:
        line.set_reactors([h])


class AssociationTests(unittest.TestCase):
    def setUp(self):
        storage = tempfile.TemporaryDirectory()
        self.addCleanup(storage.cleanup)
        self.path = Path(storage.name) / "part.dxf"
        self.doc = sample()
        self.model = self.doc.modelspace()
        self.line = self.model.add_line((0, 0), (20, 0))
        self.dim = dimension(self.model)

    def test_header_is_insufficient(self):
        self.doc.header["$DIMASSOC"] = 2
        self.doc.saveas(self.path)
        self.assertEqual(inspect_file(self.path)["evidence"], {"GEOMETRY": 1})
        self.assertEqual(inspect_file(self.path, require_persistent=True)["status"], "REVIEW")

    def test_reference_graph(self):
        fixture(self.doc, self.dim, self.line)
        self.doc.saveas(self.path)
        info = inspect_file(self.path, require_persistent=True)
        self.assertEqual(info["evidence"], {"PERSISTENT": 1})
        self.assertEqual(info["dimensions"][0]["native"]["flags"], 3)
        self.assertEqual(info["status"], "PASS")

    def test_broken_reference_chain(self):
        for kw in ({"pointer": "FFFFF"}, {"mask": 1}, {"mode": 3}, {"reactor": False}):
            with self.subTest(conditions=kw):
                doc = sample()
                m = doc.modelspace()
                line = m.add_line((0, 0), (20, 0))
                fixture(doc, dimension(m), line, **kw)
                self.assertEqual(audit_document(doc)["status"], "FAIL")

    def test_existing_wrong_target(self):
        other = self.model.add_line((0, 1), (20, 1))
        fixture(self.doc, self.dim, other)
        self.assertEqual(audit_document(self.doc)["status"], "FAIL")

    def test_layers_and_duplicate_witnesses(self):
        second = self.model.add_line((0, 0), (20, 0), dxfattribs={"layer": "OTHER"})
        self.assertEqual(audit_document(self.doc)["status"], "REVIEW")
        self.assertEqual(audit_document(self.doc, {"allowed_layers": ["0"]})["status"], "PASS")
        self.assertEqual(audit_document(self.doc, {"allowed_layers": ["BAD"]})["status"], "FAIL")
        key = self.dim.dxf.handle
        spec = {"complete": True, "dimensions": {key: {"value": 20, "witnesses": [second.dxf.handle] * 2}}}
        self.assertEqual(audit_document(self.doc, spec)["evidence"], {"INTENT": 1})
        spec["dimensions"][key]["witnesses"][0] = "FFFF"
        self.assertEqual(audit_document(self.doc, spec)["status"], "FAIL")
        self.assertEqual(audit_document(self.doc, {"complete": True})["status"], "FAIL")

    def test_intent_points_detect_same_length_shift(self):
        ref = self.line.dxf.handle
        target = {"value": 20, "witnesses": [ref, ref], "points": [[0, 0], [20, 0]]}
        intent = {"dimensions": {self.dim.dxf.handle: target}}
        self.assertEqual(audit_document(self.doc, intent)["status"], "PASS")
        target["points"] = [[1, 0], [21, 0]]
        self.assertEqual(audit_document(self.doc, intent)["status"], "FAIL")

    def test_intent_cannot_replace_native_target(self):
        fixture(self.doc, self.dim, self.line)
        duplicate = self.model.add_line((0, 0), (20, 0))
        spec = {"dimensions": {self.dim.dxf.handle: {"value": 20, "witnesses": [duplicate.dxf.handle] * 2}}}
        self.assertEqual(audit_document(self.doc, spec)["status"], "FAIL")

    def test_nested_rotation_translation_and_scaling(self):
        inner = self.doc.blocks.new("INNER")
        inner.add_line((0, 0), (20, 0))
        inner_dim = dimension(inner)
        outer = self.doc.blocks.new("OUTER")
        inserted = outer.add_blockref("INNER", (0, 0), dxfattribs={"rotation": 90})
        instance = self.model.add_blockref("OUTER", (50, 0), dxfattribs={"rotation": -90})
        dimension(self.model, 50, 70)
        info = audit_document(self.doc)
        self.assertEqual(info["counts"], {"PASS": 3})
        identity = "/".join([instance.dxf.handle, inserted.dxf.handle, inner_dim.dxf.handle])
        self.assertIn(identity, [r["id"] for r in info["dimensions"]])
        instance.dxf.xscale = 2
        self.assertEqual(audit_document(self.doc)["status"], "REVIEW")

    def test_paperspace_kept_separate(self):
        dimension(self.doc.layouts.new("Sheet2"))
        info = audit_document(self.doc)
        self.assertEqual(info["counts"], {"PASS": 1, "FAIL": 1})
        self.assertEqual(info["dimensions"][1]["layout"], "Sheet2")

    def test_same_xy_wrong_elevation_and_forged_label(self):
        self.line.translate(0, 0, .5)
        self.assertEqual(audit_document(self.doc)["status"], "FAIL")
        self.line.translate(0, 0, -.5)
        self.dim.get_geometry_block().query("MTEXT")[0].text = "99 20"
        self.assertEqual(audit_document(self.doc)["status"], "FAIL")

    def test_cli_source_protection_and_existing_output(self):
        self.doc.saveas(self.path)
        src = hashlib.sha256(self.path.read_bytes()).hexdigest()
        dest = self.path.with_suffix(".json")
        args = [sys.executable, "-B", str(ROOT / "scripts/dim_association.py"),
                str(self.path), "--require-persistent", "-o", str(dest)]
        result = subprocess.run(args, capture_output=True)
        self.assertEqual(result.returncode, 2, result.stderr)
        report = dest.read_bytes()
        self.assertEqual(json.loads(report)["sha256"], src)
        self.assertNotEqual(subprocess.run(args, capture_output=True).returncode, 0)
        self.assertEqual(dest.read_bytes(), report)
        self.assertEqual(hashlib.sha256(self.path.read_bytes()).hexdigest(), src)


if __name__ == "__main__":
    unittest.main()

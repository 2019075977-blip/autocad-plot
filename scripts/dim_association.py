"""Read-only DXF dimension association audit. Never infers a native link from proximity."""
import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass, replace
import hashlib
import json
import math
from pathlib import Path
import sys

from ezdxf.lldxf.const import DXFError
from ezdxf.lldxf.tagwriter import TagCollector
from ezdxf.math import Vec3, NonUniformScalingError

TOL = 1e-5
SUPPORTED = {"LINE", "POINT", "ARC", "CIRCLE", "LWPOLYLINE", "POLYLINE"}
UNSUPPORTED_CURVES = {"ELLIPSE", "SPLINE", "XLINE", "RAY", "3DSOLID", "BODY", "ACAD_PROXY_ENTITY"}
ERRORS = (ValueError, TypeError, AttributeError, ArithmeticError, KeyError, IndexError, DXFError)


@dataclass(frozen=True)
class Curve:
    key: str
    layer: str
    entity: object

    def transformed(self, matrix):
        return replace(self, entity=self.entity.copy().transform(matrix))


def close(a, b):
    return (a - b).magnitude <= TOL


def role(curve, p):
    """Classify an actual point on the primitive or at its center in 3D."""
    e = curve.entity
    k, a = e.dxftype(), e.dxf
    if k == "POINT":
        return "node" if close(a.location, p) else None
    if k == "LINE":
        delta = a.end - a.start
        if delta.magnitude <= TOL:
            return None
        if close(a.start, p) or close(a.end, p):
            return "endpoint"
        u = (p - a.start).dot(delta) / delta.magnitude_square
        if 0 < u < 1 and close(a.start + delta * u, p):
            return "midpoint" if close(a.start + delta * .5, p) else "edge"
        return None
    if k not in ("CIRCLE", "ARC"):
        return None
    offset = e.ocs().from_wcs(p) - a.center
    if offset.magnitude <= TOL:
        return "center"
    if abs(offset.z) > TOL or abs(offset.magnitude - a.radius) > TOL:
        return None
    if k == "ARC":
        if close(e.start_point, p) or close(e.end_point, p):
            return "endpoint"
        span = (a.end_angle - a.start_angle) % 360
        angle = (math.degrees(math.atan2(offset.y, offset.x)) - a.start_angle) % 360
        if angle > span:
            return None
        if math.radians(abs(angle - span * .5)) * a.radius <= TOL:
            return "midpoint"
    return "quadrant" if min(abs(offset.x), abs(offset.y)) <= TOL else "edge"


def find_witnesses(d, curves):
    """Linear dimensions have two point witnesses, radial ones one complete target curve."""
    if d.dimtype in (0, 1):
        result = []
        for p in (d.dxf.defpoint2, d.dxf.defpoint3):
            hits = defaultdict(set)
            for c in curves:
                hit = role(c, p)
                if hit:
                    hits[c.key].add(hit)
            result.append((p, hits))
        return result
    if d.dimtype in (3, 4):
        start, tip = d.dxf.defpoint, d.dxf.defpoint4
        center = (start + tip) * .5 if d.dimtype == 3 else start
        hits = defaultdict(set)
        for c in curves:
            if c.entity.dxftype() not in ("CIRCLE", "ARC") or role(c, center) != "center":
                continue
            if not role(c, tip) or (d.dimtype == 3 and not role(c, start)):
                continue
            hits[c.key].add("radial")
        return [(tip, hits)]
    return []


def shared_corner(hits, curves):
    """Two non-collinear edges of the same outline define one geometric vertex."""
    if len(hits) != 2 or not all(roles == {"endpoint"} for roles in hits.values()):
        return False
    selected = [c for c in curves if c.key in hits]
    if len(selected) != 2 or selected[0].layer != selected[1].layer:
        return False
    one, other = selected
    if one.key.rpartition("/")[0] != other.key.rpartition("/")[0]:
        return False
    if any(c.entity.dxftype() != "LINE" for c in selected):
        return False
    directions = [(c.entity.dxf.end - c.entity.dxf.start).normalize() for c in selected]
    return directions[0].cross(directions[1]).magnitude > 1e-8


def split_record(entity):
    """Isolate AcDbDimAssoc. Earlier 330 codes describe owner/reactor handles."""
    tags = [(t.code, t.value) for t in TagCollector.dxftags(entity)]
    record = tags[tags.index((100, "AcDbDimAssoc")) + 1:]
    header, segments = {}, []
    for code, value in record:
        if code == 1 and value == "AcDbOsnapPointRef":
            segments.append(defaultdict(list))
        elif segments:
            segments[-1][code].append(value)
        elif code in (330, 90, 70):
            if code in header:
                raise ValueError("duplicate DIMASSOC field")
            header[code] = value
    return header, segments


def native_references(doc, dim, rows, defects, pending, indexed):
    """Check the reference chain in both directions. Unsupported snap types remain open."""
    ext = dim.get_extension_dict() if dim.has_extension_dict else None
    obj = ext.dictionary.get("ACAD_DIMASSOC") if ext else None
    linked = {h for h in dim.get_reactors() if h in indexed["handles"]}
    declared = indexed["owners"].get(dim.dxf.handle, set())
    if obj is None:
        if linked or declared:
            defects.append("orphan_association")
        return {}
    if obj.dxftype() != "DIMASSOC":
        defects.append("invalid_extension_object")
        return {}
    handle = obj.dxf.handle
    record = {"handle": handle, "links": []}
    if (obj.dxf.owner != ext.handle or ext.dictionary.dxf.owner != dim.dxf.handle
            or linked != {handle} or declared != {handle}):
        defects.append("broken_dictionary_or_reactor")
    header, segments = split_record(obj)
    mask = header[90]
    record["flags"] = mask
    if header[330] != dim.dxf.handle or mask not in range(1, 16) or mask.bit_count() != len(segments):
        defects.append("invalid_dimension_pointer_or_flags")
        return record
    if header.get(70) or not rows:
        pending.append("trans_space_or_special_dimension")
    radial = dim.dimtype in (3, 4)
    if not radial and mask != 3:
        pending.append("partial_point_association")
    if radial and mask not in (1, 2):
        pending.append("special_radial_reference")
    for slot, ref in zip((n for n in range(4) if mask & (1 << n)), segments):
        links, secondary = ref[331], ref[332]
        if not links or len(ref[72]) != 1:
            defects.append("missing_object_or_snap")
            continue
        mode = ref[72][0]
        record["links"].append({"slot": slot + 1, "snap": mode, "objects": links + secondary})
        if any(doc.entitydb.get(h) is None for h in links + secondary):
            defects.append("missing_referenced_handle")
            continue
        if (len(links) != 1 or secondary or header.get(70) or ref[75] == [1]
                or not rows or (slot >= len(rows) and not radial)):
            pending.append("complex_reference")
            continue
        target = doc.entitydb.get(links[0])
        if handle not in target.get_reactors():
            defects.append("missing_geometry_reactor")
        witness = rows[0 if radial else slot]
        matches = [key for key in witness["candidates"] if key.split("/")[-1] == links[0]]
        if not matches:
            if target.dxftype() in SUPPORTED:
                defects.append("referenced_geometry_mismatch")
            else:
                pending.append("unsupported_target_type")
            continue
        if len(matches) != 1 or target.dxftype() in {"LWPOLYLINE", "POLYLINE"}:
            pending.append("nested_or_subentity_reference")
            continue
        key = matches[0]
        kinds = witness["candidates"][key]
        expect = {1: "endpoint", 2: "midpoint", 3: "center", 4: "node", 5: "quadrant"}
        if radial and mode != 3:
            pending.append("special_radial_snap")
        elif not radial:
            if mode in expect and expect[mode] not in kinds:
                defects.append("wrong_object_snap")
            elif mode == 10 and "center" in kinds:
                defects.append("nearest_point_not_on_curve")
            elif mode not in expect and mode != 10:
                pending.append("unsupported_object_snap")
        witness["recorded"] = key
    return record


def check_dimension(doc, dim, key, layout, curves, specification, indexed, persistent, incomplete, special):
    from verify_dxf import number
    failures, review, rows = [], [], []
    item = dict(id=key, layout=layout, type=dim.dimtype, witnesses=rows,
                failures=failures, review=review, evidence="UNRESOLVED")
    try:
        layer = doc.layers.get(dim.dxf.layer) if dim.dxf.layer in doc.layers else None
        if dim.dxf.get("invisible", 0) or (layer and (layer.is_off() or layer.is_frozen())):
            failures.append("invisible_dimension")
        literal = dim.dxf.get("text", "")
        if literal and "<>" not in literal:
            failures.append("suppressed_or_literal_dimension")
        if dim.dimtype not in (0, 1, 3, 4):
            review.append("special_dimension")
        if not close(Vec3(dim.dxf.extrusion), Vec3(0, 0, 1)):
            review.append("non_planar_dimension")
        if dim.override().get("dimlfac", 1) != 1:
            review.append("non_unit_dimension_factor")
        if not review:
            item["value"] = number(dim)
            for point, hits in find_witnesses(dim, curves):
                rows.append({"point": list(point), "shared_corner": shared_corner(hits, curves), "candidates": {
                    k: sorted(v) for k, v in hits.items()}})
        if incomplete:
            review.append("incomplete_geometry_scope")
        native = native_references(doc, dim, rows, failures, review, indexed)
        if native:
            item["native"] = native
        requested = specification.get("witnesses", [])
        intended_points = specification.get("points")
        if specification and (len(requested) != len(rows)
                              or abs(specification["value"] - item.get("value", 0)) > TOL):
            failures.append("intent_measurement_or_arity")
        for i, witness in enumerate(rows):
            candidates = witness["candidates"]
            if intended_points and i < len(intended_points):
                if not close(Vec3(witness["point"]), Vec3(intended_points[i])):
                    failures.append("intent_definition_point_mismatch")
            chosen = requested[i] if i < len(requested) else None
            recorded = witness.get("recorded")
            if chosen:
                witness["requested"] = chosen
                if chosen not in candidates or (recorded and chosen != recorded):
                    failures.append("intent_geometry_mismatch")
            if not candidates:
                if incomplete or special or (native and "trans_space_or_special_dimension" in review):
                    review.append("no_local_geometry")
                else:
                    failures.append("detached_definition")
            elif len(candidates) > 1 and not (recorded or chosen or witness["shared_corner"]):
                review.append("ambiguous_witness")
        if not native and persistent:
            review.append("native_association_required")
        if not failures and not review:
            item["evidence"] = "PERSISTENT" if native else "INTENT" if specification else "GEOMETRY"
    except ERRORS as error:
        failures.append("invalid_dimension_or_record")
        item["error"] = str(error)[:260]
    item["review"] = list(dict.fromkeys(review))
    item["failures"] = list(dict.fromkeys(failures))
    item["status"] = "FAIL" if failures else "REVIEW" if review else "PASS"
    return item


def validate_intent(intent):
    if not isinstance(intent, dict) or set(intent) - {"dimensions", "allowed_layers", "complete"}:
        raise ValueError("意图文件格式不符")
    if "allowed_layers" in intent:
        layers = intent["allowed_layers"]
        if not isinstance(layers, list) or not layers or not all(isinstance(k, str) and k for k in layers):
            raise ValueError("allowed_layers 必须是非空的轮廓图层名列表")
    if type(intent.get("complete", False)) is not bool or not isinstance(intent.get("dimensions", {}), dict):
        raise ValueError("complete 或 dimensions 类型不符")
    for key, row in intent.get("dimensions", {}).items():
        if (not isinstance(key, str) or not isinstance(row, dict)
                or not {"value", "witnesses"} <= set(row) <= {"value", "witnesses", "points"}):
            raise ValueError("各标注必须给出 value 和 witnesses")
        if type(row["value"]) not in (int, float) or not math.isfinite(row["value"]) or row["value"] <= 0:
            raise ValueError("意图尺寸应为有限正数")
        refs = row["witnesses"]
        if not isinstance(refs, list) or not refs or not all(isinstance(s, str) and s for s in refs):
            raise ValueError("必须给出完整的见证实体句柄")
        if "points" in row:
            points = row["points"]
            if not isinstance(points, list) or len(points) != len(refs):
                raise ValueError("points 与 witnesses 数量不符")
            for point in points:
                if (not isinstance(point, list) or len(point) not in (2, 3)
                        or not all(type(v) in (int, float) and math.isfinite(v) for v in point)):
                    raise ValueError("各意图坐标应给出 2 或 3 个有限数字")


def audit_document(doc, intent=None, require_persistent=False):
    """Audit direct and referenced block dimensions without modifying the input drawing."""
    intent = {} if intent is None else intent
    validate_intent(intent)
    specs = intent.get("dimensions", {})
    allowed = set(intent.get("allowed_layers", []))
    issues, errors, items = [], [], []
    index = {"handles": set(), "owners": defaultdict(set)}
    for record in doc.objects:
        if record.dxftype() == "DIMASSOC":
            index["handles"].add(record.dxf.handle)
            try:
                header, _ = split_record(record)
                index["owners"][header[330]].add(record.dxf.handle)
                target = doc.entitydb.get(header[330])
                if target is None or target.dxftype() != "DIMENSION":
                    errors.append("unresolved_dimension_object:" + record.dxf.handle)
            except ERRORS:
                errors.append("malformed_association:" + record.dxf.handle)
    visited = 0

    comparisons = 0

    def visit(space, name, prefix="", chain=(), inherited="0", scaled=False):
        nonlocal visited, comparisons
        curves, dims = [], []
        incomplete = False
        has_special_curves = False
        for entity in space:
            visited += 1
            if visited > 150000:
                raise ValueError("嵌套几何超出单次检查上限，需分图复核")
            k, a = entity.dxftype(), entity.dxf
            identity = prefix + a.handle
            layer = a.get("layer", "0")
            if layer == "0":
                layer = inherited
            if k == "DIMENSION":
                dims.append((entity, identity))
            elif k in UNSUPPORTED_CURVES:
                has_special_curves = True
            elif k == "INSERT":
                block = entity.block()
                if (block is None or block.block.is_xref or a.name in chain or len(chain) >= 24
                        or entity.mcount > 1):
                    issues.append("unresolved_insert:" + identity)
                    incomplete = True
                    continue
                matrix = entity.matrix44()
                distorted = scaled or any(abs(abs(s) - 1) > TOL for s in (a.xscale, a.yscale, a.zscale))
                inner, missed, special = visit(block, name, identity + "/", chain + (a.name,), layer, distorted)
                incomplete |= missed
                has_special_curves |= special
                for curve in inner:
                    try:
                        curves.append(curve.transformed(matrix))
                    except NonUniformScalingError:
                        issues.append("nonuniform_curve:" + curve.key)
                        incomplete = True
            elif k in SUPPORTED and (not allowed or layer in allowed):
                if k in ("LWPOLYLINE", "POLYLINE"):
                    if k == "POLYLINE" and not entity.is_2d_polyline:
                        has_special_curves = True
                        continue
                    curves.extend(Curve(identity, layer, e) for e in entity.virtual_entities())
                else:
                    curves.append(Curve(identity, layer, entity))
        comparisons += len(dims) * len(curves)
        if comparisons > 5_000_000:
            raise ValueError("单次候选分析超出上限，需按项目图层或图纸范围分批核对")
        for d, identity in dims:
            item = check_dimension(doc, d, identity, name, curves, specs.get(identity, {}),
                                   index, require_persistent, incomplete or scaled, has_special_curves)
            items.append(item)
        return curves, incomplete, has_special_curves

    for layout in doc.layouts:
        visit(layout, layout.name)
    found = {i["id"] for i in items}
    errors.extend("missing_dimension:" + k for k in sorted(set(specs) - found))
    if intent.get("complete"):
        errors.extend("unexpected_dimension:" + k for k in sorted(found - set(specs)))
    if not items:
        issues.append("no_dimensions")
    counts = Counter(i["status"] for i in items)
    evidence = Counter(i["evidence"] for i in items)
    status = "FAIL" if errors or counts["FAIL"] else "REVIEW" if issues or counts["REVIEW"] else "PASS"
    return {"status": status, "counts": dict(counts), "evidence": dict(evidence), "total": len(items),
            "dimensions": items, "issues": issues, "failures": errors,
            "header_setting": doc.header.get("$DIMASSOC"), "require_persistent": require_persistent}


def inspect_file(source, intent=None, require_persistent=False):
    from verify_dxf import read
    path = Path(source).resolve(strict=True)
    before = hashlib.sha256(path.read_bytes()).hexdigest()
    audit = audit_document(read(path), intent, require_persistent)
    if before != hashlib.sha256(path.read_bytes()).hexdigest():
        raise ValueError("源图在读取时发生了改变")
    audit["sha256"] = before
    return audit


def main():
    parser = argparse.ArgumentParser(description="检查 DXF 的几何见证、设计意图和 DIMASSOC 链")
    parser.add_argument("dxf", type=Path)
    parser.add_argument("--intent", type=Path)
    parser.add_argument("--require-persistent", action="store_true")
    parser.add_argument("-o", "--output", type=Path, help="仅新建 JSON 报告，不覆盖")
    opt = parser.parse_args()
    def unique_keys(pairs):
        found = {}
        for key, value in pairs:
            if key in found:
                raise ValueError(f"意图文件含重复键 {key}")
            found[key] = value
        return found

    spec = None
    if opt.intent:
        spec = json.loads(opt.intent.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_keys)
        if not isinstance(spec, dict) or not spec:
            raise ValueError("意图文件不能为空")
    report = inspect_file(opt.dxf, spec, opt.require_persistent)
    if opt.intent:
        report["intent_sha256"] = hashlib.sha256(opt.intent.read_bytes()).hexdigest()
    encoded = json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False)
    if opt.output:
        with opt.output.open("x", encoding="utf8") as out:
            out.write(encoded + "\n")
        print(report["status"], report["counts"], opt.output)
    else:
        print(encoded)
    return {"PASS": 0, "REVIEW": 2, "FAIL": 1}[report["status"]]


if __name__ == "__main__":
    try:
        sys.exit(main())
    except ERRORS + (OSError,) as exc:
        sys.exit("检查失败 " + str(exc))

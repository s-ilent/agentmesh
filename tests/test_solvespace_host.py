"""Exercise actual SolveSpace constraints and the existing profile pipeline."""
import json
import math
from pathlib import Path
import sys
import types

import numpy as np
from shapely.geometry import Point
import trimesh

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from agentmesh.solvespace import availability, load, sketch
from agentmesh.profiles import polygon, extrude


def plate(width):
    with sketch() as s:
        wp = s.add_base_2d(1)
        a = s.add_point_2d(1, 0, 0, wp)
        b = s.add_point_2d(2, width*.9, 1, wp)
        c = s.add_point_2d(2, width*.9, 75, wp)
        d = s.add_point_2d(2, 1, 75, wp)
        points = [a, b, c, d]
        lines = [s.add_line_2d(2, points[i], points[(i+1)%4], wp) for i in range(4)]
        for i, line in enumerate(lines):
            (s.horizontal if i%2 == 0 else s.vertical)(2, line, wp)
        s.distance(2, a, b, width, wp)
        s.distance(2, b, c, 80, wp)
        diagonal = s.add_line_2d(2, a, c, wp)
        center = s.add_point_2d(2, width*.4, 38, wp)
        radius = s.add_distance(2, 8, wp)
        # A circle requires a 3D normal; a 2D normal aborts this upstream C API.
        normal = s.add_normal_3d(1, 1, 0, 0, 0)
        circle = s.add_circle(2, normal, center, radius, wp)
        s.midpoint(2, center, diagonal, wp)
        s.diameter(2, circle, 20)
        result, failed = s.solve_sketch(2, True)
        assert result["result"] == s.ResultFlag.OKAY and result["dof"] == 0 and not failed
        xy = np.array([[s.get_param_value(p) for p in e["param"][:2]] for e in points])
        ct = np.array([s.get_param_value(p) for p in center["param"][:2]])
        r = s.get_param_value(radius["param"][0])
        err = max(np.abs(xy - [[0,0],[width,0],[width,80],[0,80]]).max(),
                  np.abs(ct - [width/2,40]).max(), abs(r-10))
        assert err < 1e-8
        return xy, ct, r, float(err), result


def line_control(conflict):
    with sketch() as s:
        wp = s.add_base_2d(1)
        a = s.add_point_2d(1, 0, 0, wp)
        b = s.add_point_2d(2, 8, .3, wp)
        line = s.add_line_2d(2, a, b, wp)
        s.horizontal(2, line, wp)
        if conflict:
            s.distance(2, a, b, 10, wp)
            s.distance(2, a, b, 20, wp)
        result, failed = s.solve_sketch(2, True)
        if conflict:
            assert result["result"] == s.ResultFlag.INCONSISTENT and len(failed) == 2
        else:
            assert result["result"] == s.ResultFlag.OKAY and result["dof"] == 1
        return {"result": result, "failed": failed}


def main(out):
    assert availability()["files_present"], availability()
    # An unrelated module must not be silently replaced.
    fake = types.ModuleType("slvs")
    sys.modules["slvs"] = fake
    try:
        load()
    except RuntimeError:
        assert sys.modules["slvs"] is fake
    else:
        raise AssertionError("Conflicting module accepted")
    finally:
        del sys.modules["slvs"]
    solver = load()
    assert load() is solver
    with sketch():
        try:
            with sketch():
                raise AssertionError("Nested sketch accepted")
        except RuntimeError:
            pass
    out.mkdir(parents=True, exist_ok=False)
    cases = []
    for width in (120, 180):
        xy, ct, radius, err, result = plate(width)
        # Convert mm to metres explicitly; polygonal approximation only for extrusion.
        hole = Point(*(ct/1000)).buffer(radius/1000, quad_segs=24)
        region = polygon(xy/1000, [list(hole.exterior.coords)])
        depth = .005
        mesh = extrude(region, depth)
        solid = trimesh.Trimesh(vertices=mesh["vertices"], faces=mesh["faces"], process=False)
        expected = (width*80 - math.pi*radius**2)/1e6*depth
        assert solid.is_watertight and solid.is_winding_consistent and solid.volume > 0
        assert abs(solid.volume - expected)/expected < .0001
        assert not region.covers(Point(*(ct/1000)))
        (out/f"plate-{width}.json").write_text(json.dumps(mesh, allow_nan=False))
        cases.append(dict(width_mm=width, height_mm=80, hole_diameter_mm=20,
                          center_mm=ct.tolist(), max_constraint_error_mm=err,
                          result=result, triangles=len(solid.faces), volume_m3=float(solid.volume),
                          relative_analytic_volume_error=abs(solid.volume-expected)/expected))
    report = dict(plates=cases, underconstrained=line_control(False),
                  inconsistent=line_control(True), conflicting_module_rejected=True,
                  nested_sketch_rejected=True, repeated_load_same_module=True)
    (out/"report.json").write_text(json.dumps(report, indent=2)+"\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())

"""Run the bundled native CoACD on simple and curved concave solids."""
import json
import os
from pathlib import Path
import sys
import subprocess

import numpy as np
from scipy.spatial import ConvexHull
import shapely
import trimesh

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from agentmesh.coacd_cli import availability, decompose, _read_hulls


def plane_residual(points, pieces):
    # Min over hulls of maximum normalized supporting-plane violation.
    # A sampled containment diagnostic, not a Hausdorff distance.
    residual = np.full(len(points), np.inf)
    for piece in pieces:
        eq = ConvexHull(piece["vertices"]).equations
        residual = np.minimum(residual, (points @ eq[:, :3].T + eq[:, 3]).max(axis=1))
    return residual


def l_shape():
    poly = shapely.Polygon([(0,0),(.8,0),(.8,.2),(.2,.2),(.2,.8),(0,.8)])
    triangles = shapely.constrained_delaunay_triangles(poly)
    xy = np.array([list(t.exterior.coords)[:3] for t in triangles.geoms])
    v, ids = np.unique(xy.reshape(-1,2), axis=0, return_inverse=True)
    f = ids.reshape(-1,3)
    a, b = v[f[:,1]] - v[f[:,0]], v[f[:,2]] - v[f[:,0]]
    flip = a[:,0]*b[:,1] - a[:,1]*b[:,0] < 0
    f[flip] = f[flip, ::-1]
    return trimesh.creation.extrude_triangulation(v, f, .2)


def main(out):
    out.mkdir(parents=True, exist_ok=False)
    assert availability()["files_present"], availability()
    results = {}
    cases = [
        ("l", l_shape(), 8, [(.5,.5,.1)], .001, 1.01),
        ("torus", trimesh.creation.torus(major_radius=.3, minor_radius=.08,
               major_sections=48, minor_sections=16), 24, [(0,0,0),(0,0,.08)], .001, 1.10),
    ]
    for name, mesh, budget, clear, tolerance, ratio_limit in cases:
        v, f = mesh.vertices.copy(), mesh.faces.copy()
        spec = {"schema":1,"units":"m","vertices":v.tolist(),"faces":f.tolist()}
        src = out / (name + ".json")
        src.write_text(json.dumps(spec))
        subprocess.run([sys.executable, str(ROOT / "tools/build_coacd_collision.py"),
                        str(src), str(out / name), "--max-hulls", str(budget)], check=True)
        result = json.loads((out / name / "collision-report.json").read_text())
        pieces = [json.loads((out / name / p["file"]).read_text()) for p in result["pieces"]]
        assert 1 < len(pieces) <= budget and result["hull_count"] == len(pieces)
        assert result["max_hull_vertices"] <= 256
        for p in pieces:
            hull = trimesh.Trimesh(vertices=p["vertices"], faces=p["faces"], process=False)
            assert hull.is_watertight and hull.is_winding_consistent and hull.is_convex
            assert hull.volume > 0 and hull.nondegenerate_faces().all()
        points = np.vstack((v, mesh.triangles_center))
        max_violation = max(0., float(plane_residual(points, pieces).max()))
        min_clear = float(plane_residual(np.asarray(clear), pieces).min())
        assert max_violation < tolerance and min_clear > .1
        assert .98 < result["sum_hull_to_source_volume_ratio"] < ratio_limit
        assert np.array_equal(mesh.vertices, v) and np.array_equal(mesh.faces, f)
        assert json.loads(src.read_text()) == spec
        results[name] = {**{k:x for k,x in result.items() if k != "pieces"},
                         "sample_count":len(points), "max_plane_violation_m":max_violation,
                         "min_clear_point_plane_violation_m":min_clear}
    # Fixed seed/threads: hull order can vary; compare triangle geometry sets.
    mesh = cases[1][1]
    decompose(mesh.vertices, mesh.faces, out / "repeat", max_hulls=24)
    def canonical(path):
        return sorted(tuple(sorted(tuple(sorted(tuple(p) for p in h.vertices[f]))
                                   for f in h.faces)) for h in _read_hulls(path))
    assert canonical(out / "repeat/output.obj") == canonical(out / "torus/output.obj")
    try:
        decompose(mesh.vertices, mesh.faces[:-1], out / "open")
    except ValueError:
        assert not (out / "open").exists()
    else:
        raise AssertionError("Accepted nonwatertight input")
    try:
        decompose(mesh.vertices, mesh.faces, out / "budget", max_hulls=24, max_vertices=4)
    except ValueError as exc:
        assert "budget" in str(exc)
    else:
        raise AssertionError("Ignored strict output budget")
    invalid = out / "invalid.obj"
    invalid.write_text("o a\nv 0 0 0\nv 1 0 0\nv 0 1 0\nf 1 2 3\no b\nv 0 0 1\nf 1 2 4\n")
    try:
        _read_hulls(invalid)
    except ValueError:
        pass
    else:
        raise AssertionError("Accepted cross-hull faces")
    original = os.environ["AGENTMESH_CONSTRUCTION_SRC"]
    try:
        os.environ["AGENTMESH_CONSTRUCTION_SRC"] = str(out)
        assert not availability()["files_present"]
    finally:
        os.environ["AGENTMESH_CONSTRUCTION_SRC"] = original
    report = {"fixtures": results, "repeat_unordered_triangle_geometry_equal": True,
              "open_input_rejected": True, "vertex_budget_rejected": True,
              "cross_hull_indices_rejected": True, "missing_backend_rejected": True}
    (out / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())

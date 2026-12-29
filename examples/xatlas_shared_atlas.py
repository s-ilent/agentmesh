"""Generate independent UV layouts, then repack two or more real mesh inputs together.

Outputs are new pre-bake candidates, never replacements for textured runtime assets.
"""
import argparse
import json
import os
from pathlib import Path
import sys
import numpy as np
from PIL import Image
import trimesh
import xatlas

sys.path.insert(0, os.environ["AGENTMESH_SRC"])
from agentmesh.host import uv_audit

def load(path):
    mesh = trimesh.load_scene(path, process=False).to_mesh()
    assert len(mesh.faces) and np.isfinite(mesh.vertices).all()
    # UV seams in the input need not dictate the new geometry-only layout.
    mesh.visual = trimesh.visual.ColorVisuals(mesh=mesh)
    mesh.merge_vertices(merge_tex=True, merge_norm=True)
    assert np.all(mesh.area_faces > 0), "Remove degenerate faces before unwrapping"
    return np.asarray(mesh.vertices, dtype=np.float32), np.asarray(mesh.faces, dtype=np.uint32)

def options(resolution):
    pack = xatlas.PackOptions()
    pack.resolution = resolution
    pack.padding = 4
    pack.bilinear = True
    pack.create_image = True
    return pack

def result(atlas, i, faces):
    assert atlas.atlas_count == 1
    mapping, indices, uv = atlas[i]
    assert np.array_equal(mapping[indices], faces), "Triangle correspondence changed"
    assert np.isfinite(uv).all() and np.all((uv >= 0) & (uv <= 1))
    assignment, charts = atlas.get_mesh_vertex_assignment(i)
    assert np.all(assignment == 0), f'Unassigned vertices: {np.count_nonzero(assignment != 0)}; check input units and small faces'
    assert np.all(charts[indices] == charts[indices][:, :1])
    return mapping, indices, uv, charts

def audit(tris):
    stats = uv_audit(tris)
    assert stats["outside"] == stats["degenerate"] == stats["overlap_pairs"] == 0, stats
    return stats

def edge_lengths(uv, faces):
    t = uv[faces].astype(np.float64)
    return np.linalg.norm(t - np.roll(t, 1, axis=1), axis=2)

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("out", type=Path)
p.add_argument("meshes", nargs="+", type=Path)
p.add_argument("--resolution", type=int, default=1024)
p.add_argument("--fixed-resolution", action="store_true", help="Require one exact-size shared atlas; lower density if needed")
p.add_argument("--unwrap-scale", type=float, default=1.0, help="Uniform temporary coordinate scale for xatlas geometric tolerances")
a = p.parse_args()
assert len(a.meshes) >= 2 and a.resolution >= 64 and np.isfinite(a.unwrap_scale) and a.unwrap_scale > 0
a.out.mkdir(parents=True, exist_ok=False)
parts = []
report = {"binding": xatlas.__version__, "unwrap_scale": a.unwrap_scale, "inputs": []}
for i, path in enumerate(a.meshes):
    vertices, faces = load(path)
    atlas = xatlas.Atlas()
    atlas.add_mesh(vertices * a.unwrap_scale, faces)
    atlas.generate(pack_options=options(a.resolution))
    mapping, indices, uv, charts = result(atlas, 0, faces)
    dims = np.array([atlas.width, atlas.height], dtype=np.float32)
    stats = audit(uv[indices])
    Image.fromarray(atlas.chart_image).save(a.out / f"individual-{i}.png")
    parts.append((vertices, faces, mapping, indices, uv * dims, charts))
    report["inputs"].append({"file": path.name, "triangles": len(faces), "vertices": len(vertices),
                             "charts": atlas.chart_count, "dimensions": dims.tolist(), "audit": stats})

def repack(density=0.0):
    atlas = xatlas.Atlas()
    for _, _, _, indices, uv_pixels, _ in parts:
        atlas.add_uv_mesh(uv_pixels, indices)
    pack = options(a.resolution)
    pack.texels_per_unit = density
    atlas.generate(pack_options=pack)
    return atlas

shared = repack()
report["estimated_shared_dimensions"] = [shared.width, shared.height]
if a.fixed_resolution:
    # xatlas treats resolution as approximate when texels_per_unit is zero.
    # Use its own estimated density, then request the exact page size.
    assert shared.atlas_count == 1 and shared.texels_per_unit > 0
    estimated_density = shared.texels_per_unit
    density = estimated_density * min(1.0, a.resolution / max(shared.width, shared.height)) * .95
    for attempt in range(6):
        shared = repack(density)
        if shared.atlas_count == 1 and shared.width == shared.height == a.resolution:
            break
        density *= .8
    else:
        raise RuntimeError("Could not pack one exact-size atlas within density retry budget")
    report["fixed_resolution"] = {"requested": a.resolution, "attempts": attempt + 1,
                                  "estimated_density": estimated_density, "accepted_density": density}
shared_dims = np.array([shared.width, shared.height], dtype=np.float32)
all_tris = []
for i, (vertices, faces, old_map, old_indices, old_uv_pixels, old_charts) in enumerate(parts):
    mapping, indices, uv, charts = result(shared, i, old_indices)
    source_map = old_map[mapping]
    assert np.array_equal(source_map[indices], faces)
    # Repacking should not change chart topology or triangle shape. Compare edge
    # length ratios in pixel space (rectangular atlas UVs are normalized per axis).
    before = edge_lengths(old_uv_pixels, old_indices)
    after = edge_lengths(uv * shared_dims, indices)
    ratios = after / before
    shape_error = np.max(np.ptp(ratios, axis=1) / np.mean(ratios, axis=1))
    assert np.isfinite(shape_error) and shape_error < .005, shape_error
    old_face_charts = old_charts[old_indices[:, 0]]
    new_face_charts = charts[indices[:, 0]]
    pairs = np.unique(np.column_stack([old_face_charts, new_face_charts]), axis=0)
    assert len(pairs) == len(np.unique(old_face_charts)) == len(np.unique(new_face_charts))
    all_tris.extend(uv[indices])
    xatlas.export(str(a.out / f"repacked-{i}.obj"), vertices[source_map], indices, uv)
    np.savez_compressed(a.out / f"repacked-{i}.npz", source_vertex=source_map, indices=indices, uv=uv, chart=charts)
    report["inputs"][i].update({"shared_vertices": len(mapping), "max_triangle_shape_error": float(shape_error)})
report["shared"] = {"dimensions": shared_dims.tolist(), "charts": shared.chart_count,
                    "texels_per_unit": shared.texels_per_unit,
                    "utilization_with_padding": shared.utilization, "audit": audit(all_tris)}
Image.fromarray(shared.chart_image).save(a.out / "shared-atlas.png")
(a.out / "report.json").write_text(json.dumps(report, indent=2) + "\n")
print(json.dumps(report, indent=2))

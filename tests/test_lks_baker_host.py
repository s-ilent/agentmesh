"""Exercise pinned LKS Baker's original CPU map engine outside Blender."""
import json
import os
from pathlib import Path
import sys
import types

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from agentmesh.toolkits import load, enable, status

out = Path(sys.argv[1]).resolve()
out.mkdir(parents=True, exist_ok=False)
assert status()["LKS_Baker"]["files_present"], status()
# The archive's directory differs from the canonical upstream import name.
# A conflicting installation must never be silently replaced.
fake = types.ModuleType("lks_baker")
fake.__file__ = str(out / "unrelated.py")
sys.modules["lks_baker"] = fake
try:
    load("LKS_Baker")
except RuntimeError:
    assert sys.modules["lks_baker"] is fake
else:
    raise AssertionError("Conflicting module was accepted")
finally:
    del sys.modules["lks_baker"]
mod = load("LKS_Baker")
assert mod.__name__ == "lks_baker"
assert load("LKS_Baker") is mod
try:
    enable("LKS_Baker")
except ValueError:
    pass
else:
    raise AssertionError("Unqualified Blender addon enable was accepted")

from lks_baker.bake_ops.engine.registry import list_bake_maps, resolve_bake_map
from lks_baker.bake_ops.engine.bake_map import BakeMapInput
from lks_baker.bake_ops.engine.static_utilities.mesh_data import MeshData
from lks_baker.bake_ops.engine.static_utilities.mesh_uv_charts import (
    triangle_uv_chart_ids, rasterize_triangle_chart_ids,
)
from lks_baker.bake_ops.engine.static_utilities.low_surface_atlas import rasterize_low_surface
from lks_baker.bake_ops.engine.settings.curvature_settings import CurvatureSettings
from lks_baker.bake_ops.engine.settings.ao_settings import AoSettings
from lks_baker.bake_ops.engine.map_types.ao.static_utilities.normal_height_hbao import height_map_hbao
from lks_baker.bake_ops.engine.static_utilities.coords import TangentSpaceConvention
from lks_baker.bake_ops.engine.image_filters import island_gaussian_blur, switch_normal_filter

commands = list_bake_maps()
assert len(commands) == 39
size = 128
# Two disconnected planar meshes, separate UV islands and group IDs.
v = np.array([[-1,-1,0],[0,-1,0],[0,0,0],[-1,0,0],
              [1,-1,0],[2,-1,0],[2,0,0],[1,0,0]], np.float32)
f = np.array([[0,1,2],[0,2,3],[4,5,6],[4,6,7]], np.int32)
uv = np.array([[.125,.125],[.4375,.125],[.4375,.875],[.125,.875],
               [.5625,.125],[.875,.125],[.875,.875],[.5625,.875]], np.float32)
mesh = MeshData(v, f, np.tile([0.,0.,1.], (8,1)).astype(np.float32),
                uv[f], np.array([7,7,19,19], np.int32))
source = [a.copy() for a in (mesh.vertices, mesh.faces, mesh.normals, mesh.face_uvs, mesh.face_int_ids)]
charts = triangle_uv_chart_ids(mesh)
assert len(np.unique(charts)) == 2 and charts[0] == charts[1] and charts[2] == charts[3]
ids, valid = rasterize_triangle_chart_ids(mesh, charts, size)
assert np.array_equal(ids >= 0, valid)
assert valid.sum() == 7600
pos, flat_normal, coverage = rasterize_low_surface(mesh, size)
assert np.array_equal(coverage, valid)

report = {"registry_entries": len(commands), "coverage": int(valid.sum()), "methods": {}}

def write_map(name, array):
    assert np.isfinite(array).all() and array.min() >= -1e-6 and array.max() <= 1 + 1e-6
    Image.fromarray(np.rint(np.clip(array, 0, 1) * 255).astype(np.uint8)).save(out / (name + ".png"))

def run(map_type, method, **kwargs):
    result = resolve_bake_map(map_type, method, "cpu").bake(BakeMapInput(valid, ids, **kwargs))
    field = result.meta.get("rgba", result.packed)
    assert field.shape[:2] == valid.shape
    assert np.array_equal(result.valid, valid)
    write_map(method, field)
    report["methods"][method] = {"min": float(field[valid].min()), "max": float(field[valid].max()),
                                "valid_texels": int(result.valid.sum())}
    return result

for name, method in [("uv_island", "uv_island_from_mesh"), ("group_id", "group_id_raster")]:
    res = run(name, method, low_mesh=mesh, image_size=size)
    colors = np.unique(res.meta["rgba"][valid], axis=0)
    assert len(colors) == 2 and np.all(res.meta["rgba"][~valid, 3] == 0)
    report["methods"][method]["unique_colors"] = len(colors)
res = run("wireframe", "wireframe_uv_raster", low_mesh=mesh, image_size=size)
assert np.any(res.meta["rgba"][valid, 3] > .8)
assert np.any(res.meta["rgba"][valid, 3] < .01)

# An analytic recessed height profile on chart 0 and a flat chart 1.
# This is a map-processing fixture, not a geometric AO reference.
y, x = np.mgrid[:size, :size]
height = np.zeros((size, size), np.float32)
height[ids == 0] = -5 * np.exp(-((x[ids == 0] - 34) / 6) ** 2)
dx, dy = np.gradient(height, axis=1), -np.gradient(height, axis=0)
normal = np.stack([-dx, -dy, np.ones_like(height)], -1)
normal /= np.linalg.norm(normal, axis=-1, keepdims=True)
normal[ids != 0] = [0, 0, 1]
cavity = run("ao", "normal_cavity", tangent_normal=normal).packed
assert cavity[ids == 0].min() < .8 and np.all(cavity[ids == 1] == 1)
assert np.all(cavity[~valid] == 1)
hbao = height_map_hbao(height, ids, valid, AoSettings())
write_map("height_hbao", hbao)
assert hbao[ids == 0].min() < .85 and np.all(hbao[ids == 1] == 1)
assert np.all(hbao[~valid] == 1)
report["height_hbao"] = {"min": float(hbao[valid].min()), "flat_chart_exact_white": True}

settings = CurvatureSettings()
settings.soft.radii = (1, 2, 4, 8)
settings.soft.samples_per_radius = 16
curv = run("curvature", "soft_curvature", object_normal=normal, mesh=mesh,
           image_size=size, settings=settings).packed
assert curv[ids == 0].min() < .4 and curv[ids == 0].max() > .6
assert np.allclose(curv[ids == 1], .5)
cv = run("convexity", "convexity_from_curvature", extra={"curvature_packed": curv}).packed
cc = run("cavity", "cavity_from_curvature", extra={"curvature_packed": curv}).packed
assert np.all(cv * cc == 0)
assert np.allclose((cv - cc)[valid], 2 * curv[valid] - 1)
assert np.all(cv[~valid] == 0) and np.all(cc[~valid] == 0)

# The actual upstream TBN map operation: use a known rotated frame.
shape = normal.shape
t = np.broadcast_to(np.array([0.,1.,0.],np.float32), shape)
b = np.broadcast_to(np.array([0.,0.,1.],np.float32), shape)
n = np.broadcast_to(np.array([1.,0.,0.],np.float32), shape)
osn = run("normal_object", "normal_object_from_tangent", tangent_normal=normal,
          extra={"tbn_tangent":t,"tbn_bitangent":b,"tbn_normal":n}).meta["rgba"]
expected = normal[..., [2,0,1]] * .5 + .5
assert np.max(np.abs(osn[valid, :3] - expected[valid])) < 2e-6
assert np.all(osn[~valid] == 0)
rgb = normal * .5 + .5
flip = switch_normal_filter(rgb, from_convention=TangentSpaceConvention.OPENGL,
                            to_convention=TangentSpaceConvention.DIRECTX)
roundtrip = switch_normal_filter(flip, from_convention=TangentSpaceConvention.DIRECTX,
                                 to_convention=TangentSpaceConvention.OPENGL)
assert np.array_equal(flip[..., [0,2]], rgb[..., [0,2]])
assert np.allclose(roundtrip, rgb, atol=1e-7)

# Blur control: constants on separated charts must not leak. The upstream
# >48-label fallback can merge adjacent labels; expose this negative case.
values = (ids == 1).astype(np.float32)
blur = island_gaussian_blur(values, ids, 3.0)
assert np.max(np.abs(blur[valid] - values[valid])) < 1e-6
many = np.repeat(np.arange(49, dtype=np.int32)[None, :], 8, axis=0)
many_values = (many % 2).astype(np.float32)
many_blur = island_gaussian_blur(many_values, many, 1.5)
leak = float(np.max(np.abs(many_blur - many_values)))
assert leak > .1
report["filter_controls"] = {"normal_flip_roundtrip": True, "two_island_blur": "pass",
                             "49_touching_labels_max_error": leak, "49_touching_labels": "rejected"}
assert all(np.array_equal(a, b) for a, b in zip(source, (mesh.vertices, mesh.faces, mesh.normals, mesh.face_uvs, mesh.face_int_ids)))
report["source_mesh_arrays_preserved"] = True
report["shadowing_module_rejected"] = True
report["addon_registration"] = "not supported"
(out / "report.json").write_text(json.dumps(report, indent=2) + "\n")
print(json.dumps(report, indent=2))

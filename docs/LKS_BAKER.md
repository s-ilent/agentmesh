# LKS Baker — direct CPU map processing

The pinned upstream LKS Baker Python engine runs in host Python using the
existing NumPy/SciPy/Pillow requirements. No Blender addon registration,
GPU runtime or new map algorithm is needed for the tested subset.

## Prepare and discover

```sh
python am.py setup acquisition.zip ./workspace --extra-toolkit LKS_Baker
source ./workspace/env.sh
python am.py doctor --require LKS_Baker
```

The archive directory is LKS_Baker but the upstream absolute imports expect
lks_baker. The loader binds the exact pinned package path under its canonical
import name without modifying upstream source or registering the addon.
Conflicting modules are rejected. Use a fresh host Python process.

```python
import os, sys
sys.path.insert(0, os.environ["AGENTMESH_SRC"])
from agentmesh.toolkits import load
load("LKS_Baker")
from lks_baker.bake_ops.engine.registry import list_bake_maps, resolve_bake_map
from lks_baker.bake_ops.engine.bake_map import BakeMapInput
print(list_bake_maps())
```

The 39 registry entries include untested GPU and Blender-specific methods.
Select the explicit "cpu" backend. Inspect requires_textures,
requires_textures_or and requires_meshes on the original classes.

## UV and geometry diagnostics

Use the actual triangulated receiver. Vertices and vertex normals use the
same object coordinates, face_uvs are per triangle corner, and face_int_ids
are the authored group labels. Supply matching valid coverage and integer
island IDs (-1 outside coverage).

```python
from lks_baker.bake_ops.engine.static_utilities.mesh_data import MeshData
from lks_baker.bake_ops.engine.static_utilities.mesh_uv_charts import (
    triangle_uv_chart_ids, rasterize_triangle_chart_ids,
)
mesh = MeshData(vertices, triangles, vertex_normals, face_uvs, face_int_ids)
size = 1024
ids, valid = rasterize_triangle_chart_ids(
    mesh, triangle_uv_chart_ids(mesh), size)
inputs = BakeMapInput(valid, ids, low_mesh=mesh, image_size=size)
result = resolve_bake_map("group_id", "group_id_raster", "cpu").bake(inputs)
rgba = result.meta["rgba"]
```

The tested uv_island/uv_island_from_mesh and wireframe/wireframe_uv_raster
methods use the same input. Read meta["rgba"] for color maps rather than
the packed first-channel scalar. ID colors are diagnostics, not semantic
material IDs. Validate atlas overlap and coverage independently.

## Map derivation

Arrays use float data, matching HxW coverage and chart labels. Normal
inputs are decoded unit vectors in OpenGL convention; PNG row zero is V=1.

```python
from lks_baker.bake_ops.engine.static_utilities.coords import decode_normal_rgb
normal = decode_normal_rgb(normal_rgb_float)
cavity = resolve_bake_map("ao", "normal_cavity", "cpu").bake(
    BakeMapInput(valid, ids, tangent_normal=normal)).packed
```

Normal cavity is an image-based approximation, not geometric assembly AO.
Use the existing geometric bake for actual occlusion. The original
height_map_hbao helper accepts height, IDs, valid and AoSettings; its height
scale and radius are texture-space quantities and require calibration.

For curvature/soft_curvature supply object_normal and MeshData in matching
object coordinates, plus image_size. CurvatureSettings.soft controls radii,
sample count and packing. The original cavity_from_curvature and
convexity_from_curvature methods split a midpoint-0.5 packed curvature map
through extra={"curvature_packed": packed}; retain the signed field when useful.

For normal_object/normal_object_from_tangent supply tangent_normal and
the actual per-texel TBN arrays in extra["tbn_tangent"],
extra["tbn_bitangent"], extra["tbn_normal"]. Read encoded object-space
RGBA from meta. The fixture tests a known rotated basis, not full Blender
tangent extraction. image_filters.switch_normal_filter converts encoded
OpenGL/DirectX normals by flipping green. Data maps must remain Non-Color.

## Limits and missing toolkits

- Upstream blur coalesces more than 48 island labels into connected
  components. The 49-touching-label control showed maximum error 0.617
  on an alternating 0/1 field. Do not use this path on dense touching
  charts; retain existing validated chart padding. Separated islands passed.
- The source manifest advertises Blender 4.2+, but legacy bl_info specifies
  5.1. Initial addon registration in 4.5.17 failed on the uppercase package
  name, and Blender Python lacks SciPy/Pillow in the tested environment.
  The host loader resolves the naming problem for direct CPU imports only.
- Other map methods, GPU filters, full project bake and runtime export
  are not qualified. Do not call enable("LKS_Baker").
- Material Maker has no available Godot runtime. PropGon UV Trim's pinned
  archive contains only README and LICENSE. The acquired build123d source
  requires nanocct and other missing host packages. Retain existing
  CadQuery; do not silently substitute another backend.

## Reproduce

```sh
python tests/test_lks_baker_host.py ./lks-cpu-test
```

The test writes nine PNGs and a JSON receipt using a two-chart synthetic
fixture. It checks coverage, distinct IDs, wireframe signal, flat-chart
controls, curvature-channel reconstruction, known TBN conversion,
normal flip round-trip, input preservation and the many-island rejection.
It also rejects a conflicting package and unsupported addon registration.
See [qualification receipt](../reports/qualification-lks-host.json).

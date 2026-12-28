# AgentMesh 0.24 — padded forms, convex roofs and shared trim UVs

## Padded forms and separate seam piping

Use the same assembly manifest workflow:
```sh
python build_game_asset.py examples/upholstered-panel.json ./build/pad --blender /path/to/blender --model-only
```

`cushion` and `piping` are shape kinds. Width, depth, thickness and piping
radius use the manifest's units; the direct `softgoods` API uses metres.
`roundness` (2–12) controls the superellipse perimeter and `fullness`
(0.5–4) controls the height profile. Set `high_segments` / `low_segments`
to multiples of four and `high_rings` / `low_rings` independently.
Piping follows the same perimeter; specify matching segment counts per
role and set `high_sides` / `low_sides` for its cross-section.
Keep piping separate from the cushion. Its overlap with the rim is
intentional, not a welded solid. The padded forms are symmetric authored
geometry, not simulated cloth, and must be visually reviewed.

The 500 x 400 x 100 mm example is construction-qualified in Blender;
its unique-atlas bake is not qualified.

## Equal-pitch convex polygon roofs

```sh
python tools/build_roof.py examples/convex-roof.json ./roof-mesh.json
```

The host `roofs.convex_roof(outline, pitch_deg, base_z=0)` produces a
closed metre solid. The lower envelope of the inward edge-distance
planes defines each roof face and ridge. Import the resulting
`schema:1, units:"m"` mesh JSON using the existing `mesh_file` shape.
Only convex simple footprints are supported; concave outlines and
holes are refused. This is not a general straight-skeleton solver.
Rectangular gable and hip primitives remain available in Blender.

## Explicit seam-aware transfer

Inside Blender, use `seam_transfer.transfer_uv(source, target,
source_chart, target_chart, source_layer="UVMap",
target_layer="TransferredUV", max_distance_m=0.001)`.
Both objects must be explicit triangulated meshes without unapplied
modifiers or shape keys. Supply one chart label per polygon, identifying
the corresponding source chart for each target triangle.
The method queries only the labelled source chart, checks surface
normal agreement, interpolates source corner UVs barycentrically and
audits continuity within each chart. It creates a new UV layer, never
overwrites an existing one. `transfer` also supports numeric corner
attributes and returns explicit parent triangle, barycentric and distance
arrays. `audit_corner_continuity` is intended for continuous UVs, not
split normals.

This is a constrained transfer, not automatic chart discovery. Check
the resulting UV overlap, orientation and distortion before baking.
It does not guarantee that a target triangle never bridges a source
chart boundary, or solve correspondence for arbitrary retopology.

## Shared trim sheets

This intentionally differs from the unique UV bake pipeline. A trim
texture spans the full image width, with horizontally repeating authored
strips arranged in vertical bands. Every band has a physical repeat
length and height. It may reuse texels across parts.

```json
{
  "width": 1024,
  "height": 1024,
  "gutter": 16,
  "bands": [
    {"id": "rail", "height_px": 192, "repeat_m": 0.5,
     "height_m": 0.1,
     "images": {"albedo": "rail-color.png", "normal": "rail-normal.png",
                "roughness": "rail-rough.png", "metallic": "rail-metal.png"}}
  ]
}
```

All authored images must be the band height and full sheet width, have
matching channel sets and be 8-bit. Supply tileable U artwork; no implicit
resampling. `tools/build_trim.py spec.json ./trim-output` assembles the channels,
duplicates edge rows into gutters, packs metallic/roughness into glTF
G/B, and records named band UV extents. Use RGB albedo and normal maps
and grayscale scalar maps. Other channels can be composed, but the direct
material adapter binds only albedo, tangent normal and packed
metallic/roughness.

```python
import json
from pathlib import Path
from agentmesh.trim_blender import assign, material

folder = Path("./trim-output")
spec = json.loads((folder / "trim.json").read_text())
layer = assign(obj, [0, 1], spec["bands"]["rail"],
               origin=(0, 0, 0), u=(1, 0, 0), v=(0, 1, 0))
obj.data.uv_layers.active = layer
layer.active_render = True
mat = material("Shared rail trim", folder)
obj.data.materials.append(mat)
```

Use explicit face indices, a local metre coordinate frame and a band
whose physical height contains the selected faces. `assign` writes
only the selected face loops; map all faces assigned to this material.
Apply scale first if physical mapping must match world dimensions.
U is allowed outside [0,1] and repeats; V is restricted to the band.
The material uses repeating samplers, sRGB albedo and non-color PBR
data. Use the direct `core.export_glb` path, not the unique-atlas
coverage/overlap gates. A shared sheet's smallest mips can mix bands;
gutters are not a guarantee against all mip bleeding.

## Reproduction

```sh
python tests/test_softgoods_roof_trim.py --trim-fixture ./trim-test
blender -b --python-exit-code 1 -P tests/test_softgoods_blender.py
blender -b --python-exit-code 1 -P tests/test_trim_export.py -- ./trim-test/composed
```

See `softgoods-roofs-trim-qualification.json (historical; see reports/history.json)`. The direct GLB
fixture retained U=0..3 and albedo/normal/metallic-roughness bindings;
the new UV layer transferred with zero measured error in that fixture.
The convex roof and cushion geometry checks passed. These are targeted
tests, not full historical regression or renderer qualification.

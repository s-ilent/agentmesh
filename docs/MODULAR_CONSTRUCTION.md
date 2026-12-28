# Measured modular construction and shared metric UVs

Use dimensioned modules and explicit joints when the reference is built from
repeated components. See also `REFERENCE_DRIVEN_PRODUCTION.md`.

## Generate a removable panel assembly

```sh
python am.py modules examples/measured-panel-array.json ./module-input
python am.py build ./module-input/manifest.json ./model --blender /path/to/blender --model-only
```

The example uses **synthetic** noisy observations of nominal 600 mm grid
centres, not measurements taken at the Unity Japan office. Input schema 1
uses metres. `count` is the number of panels in X/Y. Each `axes.x`/`axes.y`
record contains `observations` of known integer `index` and `position_m`,
optional positive `weight`, `max_error_m`, and optional holdout observations
at distinct indices. `expected_pitch_m` plus `pitch_tolerance_m` gates a
known nominal module. The two axes must already be expressed in an authored
orthonormal frame. The solver fits independent origin/pitch values by weighted
least squares; it does not infer grid indices or orientation, remove outliers,
or discover a grid from scans. The origin is the centre of module zero.

`gap_m`, `thickness_m` and `mount_inset_m` control the plate dimensions,
physical gap and four corner mount positions. `hardware` specifies shaft and
hole radii, head radius/height, shaft length, hex socket apothem/depth and
optional top head bevel. The assembly generator rejects insufficient radial
clearance, out-of-envelope mount locations and inadequate shaft length. The
reported radial clearance uses the inscribed radius of the actual polygonal
hole, not just nominal circular diameters. Heads seat at the top surface; no
substrate, thread engagement or structural claim is implied. The fixture
contains actual apertures cut through the plates and real hex recesses in
single closed simplified fastener solids. Review density and choose lower
segment counts in a separate authored manifest where appropriate; the test
uses 48-segment holes at both resolutions, 24/60-segment fasteners. Preserve
compatible cutter/shaft tessellation and physical fit when editing.

The generated metre manifest contains independently named group pivots,
plates, fasteners and mounting datums; all source observations remain in the
input spec, with the measurement report alongside the generated manifest.
`socket_fastener` is independently usable as a manifest shape with
`shaft_radius`, `shaft_length`, `head_radius`, `head_height`,
`socket_apothem`, `socket_depth`, `head_bevel`, `low_segments`, `high_segments`
(lengths follow manifest units; segment counts multiples of six).
Local Z=0 is the head seat. Use actual bevel dimensions and check the shading
and silhouette; no screw-thread approximation or mechanical rating.

## Assign shared metric UVs

For static planar faces, optionally specify `metric_uv` on each manifest part:

```json
{"repeat":[0.25,0.25],"frame":"world","origin":[0,0,0],
 "grain":[1,0,0],"fallback":[0,1,0],"layer_name":"MetricUV"}
```

Repeat and origin use manifest units. Grain is the preferred positive U axis,
projected onto each face; fallback is used when that axis is parallel to the
normal. V follows a right-handed face frame. World mode uses actual world
coordinates, so same-oriented coplanar faces retain shared scale and phase
across independently placed modules. Part mode follows local axes and requires
applied scale. Different face orientations intentionally produce seams. This
is planar per-face metric projection, not a continuous curved unwrap.
Rejects nonplanar faces, invalid axes and existing layer names; other UV
layers are left unchanged. The layer is generated after parent transforms.

Direct Blender API:

```python
from agentmesh.metric_uv import assign
layer, report = assign(obj, repeat_m=(.25,.25), frame='world',
                       grain=(1,0,0), fallback=(0,1,0))
```

The example uses procedural recipe materials in editable assembly. To export
shared PBR tile textures instead, generate a tile whose `period_m` matches the
metric UV repeat and use the existing `texture_blender.material` function.
Operate on runtime copies, triangulate before computing tangents, set the
metric UV layer active/render, assign the same material object to all modules,
and export with `core.export_glb`. For example:

```python
from agentmesh.texture_blender import material
from agentmesh.core import triangulate, export_glb
mat = material('Shared tile', '/path/to/texture', layer_name='MetricUV')
for obj in runtime_copies:
    triangulate(obj)
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    obj.data.uv_layers.active = obj.data.uv_layers['MetricUV']
    obj.data.uv_layers['MetricUV'].active_render = True
    obj.data.calc_tangents(uvmap='MetricUV')
export_glb(runtime_copies, '/path/to/panels.glb')
```

The full unique-atlas pipeline deliberately replaces receiver UVs; use model-only
and the shared-material path when you want to keep tiled coordinates. This new
example's editable assembly and separate plate-only tiled export are qualified;
the full mounting assembly is not a new bake-qualified asset. No Unity runtime
or visual approval is implied.

## Tests

`python tests/test_modules.py` exercises measured-grid gates, holdouts, clearances
and projected texture phase. `python tests/test_modules_bridge.py /path/to/blender
/tmp/fresh-test-directory` builds the 20-part assembly at both resolutions,
checks all actual bores/socket floors with BVH rays, verifies flat-face normals
and physical UV phase, and exports four triangulated plates using one shared PBR
material with tangent data and pixel-exact embedded images. The qualification
runner includes both checks. Generated files remain outside the source package.

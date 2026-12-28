# Scalar pose corrective blendshapes (0.36)

Use when a single shared rest correction is insufficient. This extends the
linear-skinning capture in `POSE_FITTING.md`; all coordinates remain metres.
Capture all training and held-out authored frames together. Map each captured
pose name (integer frame as a string in Blender captures) to one scalar pose
coordinate, e.g. a measured bend angle in degrees. The caller must supply the
meaning of that coordinate; no automatic angle inference.

```sh
python am.py correctives source.json settings.json ./correctives
```

Example settings for a seven-frame capture:

```json
{
  "controls": {"1":0,"2":35,"3":-35,"4":55,"5":20,"6":-20,"7":45},
  "training": ["1","2","3","4"],
  "base_control": 0,
  "pins": [0,1,2],
  "clearance_m": 0.002,
  "margin_m": 0.0015,
  "max_move_m": 0.012,
  "max_edge_strain": 0.25
}
```

Select actual pinned attachment vertices. Train individual rest shapes at
ordered knots, with the existing signed-distance multi-pose fitter used for
each knot separately. Blend adjacent rest shapes linearly, not posed meshes.
The nominated base knot becomes the corrected Basis; other knots become
relative shape keys. Validate all captures, including held-out frames never
used during fitting, against sampled body clearance and rest/posed geometry
budgets. A failed held-out pose is an error, not an invitation to silently
relax constraints. Add more authored samples if necessary. This is sampled
validation, not continuous collision-free interpolation or a global
self-intersection certificate. The host rejects values outside the knot range.

Blender application (source garment must match capture):

```python
from agentmesh.corrective_blender import corrective_copy
fitted, control, report = corrective_copy(
    garment, body, '/tmp/source.json', '/tmp/correctives')
control['pose_control'] = 35.0
control.update_tag()
bpy.context.view_layer.update()
```

Creates an independent mesh and independent empty controller; original rig,
material assignments, vertex groups and UVs retained. The controller is an
explicit input, not automatically linked to the skeleton. Keyframe it or
bind it to an independently verified pose parameter. Native drivers use
bounded piecewise-linear hat weights and clamp beyond the end knots; this
clamping is not a validated extrapolation. Basis is a corrected neutral
shape, not necessarily the original rest mesh. A scalar controller must be
sufficient to disambiguate the pose; multidimensional poses need a different
solver. At every captured frame the bridge sets the actual scalar value,
compares evaluated shape keys + linear skinning against host predictions,
and rejects detected body or nonadjacent self-intersections. It restores the
scene frame and resets the controller to the base knot after validation.
For a non-base current frame, set the correct controller value before review.

Shape keys are native Blender relative keys. Unity/VRChat driver/animation
conversion, rig-specific corrective animation authoring, dual quaternion
skinning, existing shape-key merging and multi-axis activation are not
implemented. No FBX/Unity runtime export claim is made.

Regression: `tests/test_corrective.py`, and
`python tests/test_corrective_bridge.py /path/to/blender /tmp/bridge-test`.

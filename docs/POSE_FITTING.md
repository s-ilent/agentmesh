# Multi-pose garment clearance fitting

Correct shared garment rest geometry against explicit posed body surfaces.
This complements nonrigid registration (for initial shape adaptation), skin
weight transfer and cloth draping. It does not infer a rig or garment parts,
modify weights, or generate pose-driven corrective shape keys in the shared-rest solver. See `CORRECTIVE_SHAPES.md` for the separate explicit scalar corrective workflow.

## Capture a rigged garment

Inside Blender 4.5:

```python
from agentmesh.pose_fit_blender import capture, fitted_copy
capture(garment, body, [1, 20, 40, 60], ["root", "bend"], "/tmp/source.json")
```

Supply your actual authored integer pose frames and all deform bone names
used by the garment. The garment must have one unmasked linear Armature
modifier, normalized vertex-group weights, no shape keys or custom normals,
and stable garment/armature object world transforms. Preserve Volume
(dual-quaternion skinning), bone envelopes, animated object transforms and
other garment modifiers are unsupported. The capture compares explicit
linear skinning against the evaluated Blender garment at every frame. The
body may use evaluated modifiers, but its resulting surface must be a valid
closed, consistently outward oriented solid. Detected nonadjacent body
triangle intersections are rejected. The original scene frame is restored.

## Fit the shared rest shape

Host Python, with the usual NumPy/SciPy/Trimesh dependencies:

```sh
python am.py pose-fit /tmp/source.json settings.json /tmp/fitted
```

Example settings (metres):

```json
{
  "clearance_m": 0.002,
  "max_move_m": 0.012,
  "max_edge_strain": 0.25,
  "pins": [0, 1, 2],
  "iterations": 20
}
```

Replace pin indices with the actual attachment vertices. The host capture
schema also accepts explicit metric rest vertices, triangle faces, normalized
weights, and named poses containing rigid 4x4 bone matrices and posed body
vertices/faces. Every bone transform is in the same world/rest coordinate
frame as the garment. `pose_fit.skin` exposes the linear skinning formula.

The solver linearizes active signed-distance constraints at vertices, unique
edge midpoints and triangle centroids across all poses. Corrections are
solved in rest space through each vertex's blended affine transform, with
edge smoothing and displacement regularization. Backtracking rejects geometry
budget violations; `max_edge_strain` limits added stretch relative to the
original rest shape and the original skinned geometry at each input pose.
`margin_m` (default .00075) is an internal target buffer, `tolerance_m`
(default .00005) a numerical acceptance tolerance. A candidate that does not
meet sampled clearance is rejected rather than silently emitted. Settings
include `smoothing`, `margin_m` and `tolerance_m` if explicitly needed.

The result is `fitted.json` and `pose-fit-report.json`, with compact per-pose
metrics, source and fitted file hashes. These hashes check byte identity,
not provenance or a security signature. Use a fresh output directory.

## Apply and validate in Blender

```python
corrected, report = fitted_copy(garment, body, "/tmp/source.json", "/tmp/fitted")
```

The adapter rechecks original rest geometry, weights, pose transforms and
body geometry. It creates an independent garment mesh with the same Armature
modifier, UVs, groups and materials. Each captured frame is evaluated in
Blender; garment/body surface intersections and nonadjacent garment
self-intersections are rejected. Original geometry and pose frame are retained.
For independent unseen poses, capture those poses separately and use host
`pose_fit.audit_clearance` on the corrected rest positions. Also inspect the
actual posed garment in Blender. The regression includes three held-out bends.

## Scope and limitations

This is a shared rest-shape correction, not a general pose-dependent corrective
blendshape solver, automatic garment correspondence, or cloth simulation.
Signed clearance uses exact closest triangles and numerical solid-angle
winding; the full winding scan scales with the number of query samples times
body triangles and is best suited to modest proxy meshes. Use carefully
validated body collision proxies for larger assets. No guarantee of clearance
between samples, continuous collision freedom between authored poses, or
unseen-pose validity. Adjacent triangle self-intersections are not certified.
Closed garment containment without sampled points inside is not ruled out.
The collision solver cannot resolve incompatible pins or geometry budgets.

## Regression

```sh
python tests/test_pose_fit.py
python tests/test_pose_fit_bridge.py /path/to/blender /tmp/pose-fit-qualification
```

The controlled two-bone sleeve is a test fixture, not a production garment.
Detailed generated meshes and logs belong in external build directories.

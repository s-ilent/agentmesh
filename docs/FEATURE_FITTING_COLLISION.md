# AgentMesh 0.25 — editing, correspondence, draping and collision

Use these tools on explicit, approximately aligned meshes. Preserve the
original editable source. All distances are metres. Reusable components are
implemented inside Blender unless explicitly described as host-side.

## Automatic UV chart correspondence

```python
from agentmesh.correspondence import transfer_uv_auto

layer, labels, report = transfer_uv_auto(
    source, target, source_layer="UVMap",
    target_layer="TransferredUV", max_distance_m=.002,
    ambiguity_m=.00001, normal_dot_min=.5)
```

Source and target must be static triangulated meshes with applied modifiers
and no shape keys. Source charts are extracted from shared UV edges.
An optional per-face `source_part` and `target_part` restricts search to the
same explicit logical part, even with coincident shells. Seven inset samples
on each target triangle must agree on the nearest compatible chart. The
algorithm rejects ambiguous, too-distant or seam-crossing samples instead
of choosing arbitrary chart labels. Source/target corner normals are
geometric triangle normals for compatibility checks.

All three corners are subsequently transferred with the existing explicit
chart-constrained interpolation, and continuity is checked in float32.
The object adapter refuses overwriting existing UV layers and collapsed UV
triangles. This is sampled correspondence, not proof that every point lies
on the correct chart. It does not split target triangles across seams,
certify global UV orientation or replace the unique-atlas overlap audit.
For problematic regions, split geometry along source chart boundaries or
use explicit chart assignments. `automatic_transfer` exposes the same
array-level workflow for scalar/vector corner attributes.

## Feature-protected candidate editing

```python
from agentmesh.mesh_edit import remesh

candidate, report = remesh(
    part, mode="quad", target_faces=800,
    max_error_m=.001, feature_error_m=.0005,
    feature_angle_deg=35, feature_spacing_m=.001)
```

The existing plain pre-UV mesh restrictions apply. The optional feature
gate extracts source and candidate boundary/sharp edge segments and compares
them in both directions. The candidate is removed if feature sets disappear,
appear or exceed the sampled deviation budget. The original stays intact.
This gate does not force the remesher to preserve a feature, or prove exact
Hausdorff correspondence. For explicit holes, seams or creases, call
`feature_guard.compare` on authored source and candidate segment arrays
(shape N x 2 x 3). Keep important physical details on independently authored
low-poly geometry if the remesher cannot preserve them.

## Fit existing softgoods and transfer skin weights

```python
from agentmesh.fitting import fit_object, transfer_groups

fitted, report = fit_object(
    garment, body, clearance_m=.003, max_move_m=.02,
    max_strain=.15, pins=[10, 11])
report = transfer_groups(
    body, fitted, groups=["pelvis", "spine", "thigh.L", "thigh.R"],
    max_distance_m=.03, max_influences=4,
    max_discarded_weight=.05)
```

The surface fitting tool takes a static, already roughly aligned garment
and body; moves vertices to nearby outward-facing body triangles plus a
clearance; preserves fixed pins; rejects excessive movement, edge strain,
triangle reversal and final body surface intersections. It samples signed
clearance at vertices, edge midpoints and triangle centroids. The specified
offset is a vertex target; actual sampled clearance is reported and may
be lower near curvature. This is not a global garment fitting algorithm
or proof of self-intersection freedom. Fitted copies retain topology,
UVs, material assignments and vertex groups; source is not edited.

Weight transfer interpolates named normalized source deform groups,
limits influence count, normalizes the result and optionally rejects
discarded weight above a specified budget. Only explicitly named groups
are transferred; existing target groups with those names are refused.
It does not add an armature modifier or solve bone correspondence. The
array API accepts part restrictions when surfaces are close together.
Always review pose deformation after fitting.

## Native cloth draping

```python
from agentmesh.cloth import drape

result, report = drape(
    cloth_panel, [collider], pins=[0, 12],
    frames=22, quality=5, collision_distance_m=.004,
    max_move_m=.5, max_strain=.15, self_collision=True)
```

A native Blender cloth simulation is evaluated in an isolated temporary
scene on copied meshes. The original scene, source geometry and UVs
remain intact. Frame count and quality are bounded; CPU simulation is
synchronous. The output is a new static mesh with original topology,
UVs, material assignments and group data. Explicit pins are checked for
movement; edge strain, displacement, degeneracy and final collider
surface intersections are gated. Self-collision is enabled by default
but is not independently certified. Use this for draping fabric panels
over furniture and simple colliders, not automatic garment sewing,
rigging, posed collision certification or arbitrary dynamic scenes.

## Exact orthogonal 3D collision boxes (host Python)

```sh
python tools/build_orthogonal_collision.py metre-mesh.json collision.json
```

`orthogonal_collision.decompose` accepts a closed outward axis-aligned
orthogonal triangle mesh. It partitions the finite coordinate grid using
oriented surface crossings, verifies all oriented exterior plane unions
against the source and merges disjoint occupied cells into convex boxes.
Volume and boundary mismatch gates are independent. Output contains
box centers, dimensions and volumes in metres. Supports multi-level
non-prismatic room solids and openings, not rotated arbitrary geometry.
Nearly coincident planes or excessive grids are rejected, not snapped.
Use the previous exact prism decomposition for extruded arbitrary planar
profiles. General 3D CoACD remains unavailable (backend not installed).

## Tests

- `blender -b --python-exit-code 1 -P tests/test_correspondence_fitting.py`
- `blender -b --python-exit-code 1 -P tests/test_cloth_drape.py`
- `python tests/test_orthogonal_collision.py`

See `feature_fitting_collision_qualification.json (historical; see reports/history.json)` for measured
results and rejected controls. Automatic transfer recovered both sides
of a UV seam on a subdivided target, rejected crossed/ambiguous seams,
and preserved normalized skin weights. Native cloth simulation retained
both pins and original UVs; no final collider surface intersections
were detected. A stepped orthogonal solid with an opening decomposed
into five boxes with zero measured boundary difference. Previous
construction and remeshing/pattern regression tests passed. No generated
models or bake outputs are included in the package.

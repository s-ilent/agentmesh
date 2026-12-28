# Local hard-surface refinement (0.42)

Use these operations on the existing editable model when a particular
manufactured surface, panel or edge needs correction. They implement
part of the Tsumiki-informed refinement protocol in
[REFERENCE_DRIVEN_PRODUCTION.md](REFERENCE_DRIVEN_PRODUCTION.md), without
requiring new photo calibration, sampling or asset reconstruction.

The APIs run inside Blender 4.5. Work on explicitly selected faces or
edges; each operation returns an independent object copy and a compact
diagnostic dictionary. Rejected candidates are removed. The original
mesh remains unchanged. Inputs are metres. Call
`bpy.context.view_layer.update()` before selecting world-space geometry.

## 1. Correct selected flat-face normals

```python
from agentmesh.refine import flatten_normals

corrected, report = flatten_normals(
    housing,
    face_indices=[12, 13],
    max_angle_deg=0.25,
    max_other_change_deg=0.15,
)
```

Select only intended planar faces, not bevels or curved surface patches.
This sets their split/corner normals to the geometric face normal while
retaining existing corner normals elsewhere within the specified angular
tolerance. Blender's native custom-normal storage can create smoothing
splits; the actual resulting directions are audited. The mesh topology,
positions, UVs, material assignments and vertex groups are not rewritten.
Existing custom normals can be corrected in a second pass.

For intentional flat facets on curved objects, this is not a smooth
curvature reconstruction method. Do not indiscriminately apply it to all
faces. Inspect the transition under grazing light. Changed normals may
change tangent bases: regenerate relevant tangent-space normal bakes
before shipping a runtime asset.

## 2. Re-align selected panel surfaces

```python
from agentmesh.refine import align_planes

corrected, report = align_planes(
    cabinet,
    [
        {"faces": [4, 5], "point_m": [0, 0, .03], "normal": [0, 0, 1]},
        {"faces": [6, 7], "point_m": [.06, 0, 0], "normal": [1, 0, 0]},
    ],
    max_move_m=.003,
    max_edge_strain=.06,
    pinned_vertices=[],
)
```

The points and normals define explicit world-space target planes. The
solver computes minimum-norm displacement for vertices of the selected
patches, satisfying adjoining plane equations together. Unselected
vertices and explicit pins remain fixed. Unselected faces sharing moved
vertices may change; the edit checks triangle orientation, edge strain,
evaluated triangulation and detected nonadjacent
intersections. Incompatible constraints reject instead of compromising
the specified planes.

Use static, explicit meshes with no custom normals, shape keys, modifiers,
constraints or animation. Triangulate beforehand if an n-gon's
triangulation would change. Use explicit face IDs; these are not a
plane-discovery or automatic manufacturing reconstruction algorithm.
UVs and other attributes are copied, not reparameterized. Recheck
stretched areas and rebake if the geometry correction affects the atlas.
Intersection checks are not a global exact-arithmetic collision proof.

## Uniform edge bevel (simplest choice)

For one common width, use the existing `mesh_edit.bevel_edges` API instead
of the weighted multi-width operation below. Select the current vertex pairs
on a plain closed pre-UV solid; keep the source and inspect the candidate.

```python
from agentmesh.mesh_edit import bevel_edges
candidate, receipt = bevel_edges(housing, edge_keys, width_m=.002,
                                 segments=2, max_error_m=.002)
```

See [the qualification guide](PRODUCTION_REGRESSIONS.md).

## 3. Apply distinct edge bevel offsets

```python
from agentmesh.refine import bevel_widths

corrected, report = bevel_widths(
    sharp_housing,
    [
        {"vertices": [0, 1], "width_m": .001},
        {"vertices": [6, 7], "width_m": .003},
    ],
    segments=5,
    protected_vertices=[2, 3],
    max_error_m=.004,
)
```

Use a plain static **pre-UV sharp-edge construction mesh**, with positive
unit-scale transform and at most one material. This is a native Blender
weighted bevel, applied once using the maximum offset and normalized
edge weights. No uniform global bevel and no automatic clamp. Selected
edges must be nonplanar and manifold. Output is checked for closed valid
topology, positive volume, nonadjacent intersections, optional sampled
surface error and protected vertex positions.

Requested widths are Blender OFFSET inputs, not certified CAD fillet
radii. Interacting corners may change the actual transition geometry;
inspect the result, especially unequal widths meeting at a junction.
This does not remove old bevels or preserve UVs while adding topology.
For supported convex rounded parts, the existing `am.py bevel-parent`
can recover a sharp parent before authoring replacement bevels. Keep
the original source and do not destroy a completed atlas to make a
minor shading correction.

## Review and qualification

The operations are targeted corrections, not a new construction pipeline.
Use ordinary matched-angle and close-up review images, inspect actual
manufacturing logic, and use the appropriate high/low-poly workflow.
Camera-pose automation remains a deferred TODO.

Run `blender -b --python-exit-code 1 -P tests/test_refine.py` to exercise:
- selected normals with exactly retained geometry/UV/materials, a vertex
  group and repeat correction on existing custom normals;
- two plane patches meeting at shared vertices, movement and pin rejection;
- different bevel offsets at two disjoint edges of a closed enclosure,
  tangent-point measurements and protected-vertex rejection.

These are synthetic construction/refinement regressions, not real-asset
visual approval or fresh normal-map bake qualification.

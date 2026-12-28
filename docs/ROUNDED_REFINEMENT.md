# Existing rounded surface refinement (0.44)

Use this tool to correct uneven molded transitions in an existing housing,
not as a substitute for the initial model or as a general CAD fillet solver.
It follows the Tsumiki-informed model refinement guidance in
[REFERENCE_DRIVEN_PRODUCTION.md](REFERENCE_DRIVEN_PRODUCTION.md).

## Identify the strip

Select a connected rectangular strip of existing quads across a rounded
transition, and specify the ordered vertices of one end cross-section.

```python
from agentmesh.rounded_refine import trace_quad_strip, refine_strip

rows = trace_quad_strip(housing, selected_face_ids, first_row_vertex_ids)
```

Tracing follows opposite quad edges and rejects forks, missing cells,
revisited vertices and inconsistent rows. It does not discover which
surface should be rounded. For an explicitly triangulated mesh, supply
the complete ordered vertex rows yourself; each cell must be a quad or
two triangles sharing the cell diagonal.

The first and last vertex of every row are the tangent rails, not the
ends of the housing. All rows must have the same number of vertices.
By default the two end cross-sections remain pinned as well, and must
already agree with the intended profile within tolerance. Other vertices
outside the strip stay fixed. Movable vertices incident to unrelated
polygons are rejected unless explicitly pinned (and already correct).

## Repair profile shape

```python
corrected, report = refine_strip(
    housing, rows,
    start_normals=[1, 0, 0],
    end_normals=[0, 0, 1],
    mode='circle',
    max_move_m=.0005,
    max_edge_strain=.15,
    analytic_normals=True,
)
```

Normals are explicit **world-space outward support directions**. They can
be one vector per rail or one per cross-section. The solver derives
section centers/radii from the existing endpoints and normals, so the
rails do not move. Use `mode='circle'` for compatible circular sections
between support directions separated by 5–175 degrees; use `mode='ellipse'`
for orthogonal supports with unequal offsets. Negative signed radii are
supported for concave sections. Inconsistent rails are rejected, not
moved or approximated beyond `rail_tolerance_m` (default 2 micrometres).

The profile samples are normally spaced uniformly in angle; optionally
provide a strictly increasing `parameters` array starting at 0 and ending
at 1, one fraction per row vertex, shared across rows. These are angular
fractions, not equal-length arc spacing for an ellipse. Correct section
spacing and ripple only where the intended manufactured shape is known.
Do not circularize deliberately asymmetric design surfaces.

Geometry refinement accepts varying row normals/radii when the explicit
rails admit each section. This is section-wise construction, not a
general swept-surface C1/G2 guarantee. Variable sections were not
independently qualified in this release. For more general designed
surfaces, use existing surfacing/patch/loft tools rather than forcing a
circular fit.

## Repair highlights

`analytic_normals=True` optionally sets split normals on the corrected
strip from the analytical circular/elliptical cross-section. This path
requires constant support normals and identical sections translated along
the cross-section axis. It rejects changing profiles because section
normals alone would not describe the actual three-dimensional sweep.
The sampled analytic arc is tangent to the specified support directions;
finite mesh chords still approximate that arc. Selected custom normals
are checked against their target and unselected normals on the corrected
mesh must remain within 0.15 degrees. Review grazing light and adjacent
panel normals rather than treating the numerical result as visual approval.

## Preserve and validate

The input is a static explicit mesh without modifiers, constraints,
animation, shape keys or existing custom normals. Clear/re-author old
custom normals before geometry changes. The returned independent object
copy retains original topology, UV coordinates, material assignment,
vertex groups and other mesh attributes, and does not change the source.
Unedited vertex coordinates remain bit-exact in local space; world-space
positions are checked to 0.1 micrometre (allowing transform rounding).
Movement, edge strain, triangle orientation, actual evaluated target
positions and nonadjacent intersection detection are gated. Checks are
not exact global self-intersection certification. Quad triangulation may
change; the actual resulting triangles are checked. Pinned samples within
rail tolerance retain their source coordinates.

Preserved UV coordinates do not imply preserved texel density: moving
vertices can stretch their surface charts. Inspect corrected regions and
rebake affected tangent-space normal maps. The default maximum edge
strain is 15%; explicitly increase only when correcting a visibly bad
strip and when the resulting UV stretch is acceptable. The deliberately
irregular circular/elliptical fixtures used a 50% budget, with measured
maximum strain about 34%. Keep the original model and existing atlas
until the correction is approved.

## Qualification

`blender -b --python-exit-code 1 -P tests/test_rounded_refine.py` tests
circular and elliptical housing strips with uneven source profile spacing,
quad tracing, preservation of other surfaces/UVs/materials/groups,
analytical shading, and a rotated nonorthogonal concave triangle strip.
Negative controls reject missing cells, incompatible rails, conflicting
pins, insufficient movement budget and nonorthogonal ellipse normals.
All are synthetic native Blender checks; no production model or new bake
has been qualified. Camera-pose estimation remains deferred.

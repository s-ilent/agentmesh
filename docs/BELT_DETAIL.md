# Continuous housing seams and molded bands (0.45)

Refine existing housings with physical wrapped grooves, stepped seams,
raised ribs and rounded U profiles. This is local geometry refinement,
not a whole-part remesh or new reference-sampling workflow. Use the
Tsumiki-informed [refinement guide](REFERENCE_DRIVEN_PRODUCTION.md).

## Select the band, specify the profile

Inside Blender 4.5, select one complete closed row of quad faces around
an existing prismatic part. The two rails must be matching planar loops
related by a constant translation perpendicular to their cross-section.
Their polygonal outline may contain straight, curved (tessellated) and
concave sections. The remainder of the part need not be prismatic.

```python
from agentmesh.belt_detail import trace_belt, refine_belt, seam_profile

# Explicit selected face indices, not automated feature discovery.
a, b = trace_belt(housing, band_face_ids, direction=(0, 0, 1))
profile = seam_profile(.006, .0015, belt_width_m=.016,
                       bevel_m=.0008, floor_material_index=1)
refined, receipt = refine_belt(housing, a, b, profile,
                               max_offset_m=.003)
```

`direction` is object-local and chooses which rail comes first; change
it if the belt axis is not Z. Existing ordered rail indices can also be
provided directly. All lengths are metres. Apply scale first and update
the Blender view layer. `belt_width_m` is the axial distance between the
existing rails, `width_m` the total seam width including slopes, and
`depth_m` positive for grooves, negative for ridges. Zero bevel gives
vertical steps. The specified floor material must already exist.

For smoother grooves, use a rounded U profile:

```python
from agentmesh.belt_detail import rounded_seam_profile
profile = rounded_seam_profile(.008, .002, belt_width_m=.016,
                               lip_radius_m=.0006,
                               bottom_radius_m=.0005,
                               segments=8,
                               floor_material_index=1)
```

Both rounded radii refer to the axial/support-plane normal section.
The tool samples quarter-circle arcs; corner miters are not true CAD
rolling-ball fillets. Use fewer profile/outline segments where the
runtime silhouette allows it, and more donor detail as needed. Inspect
physical width, depth and highlights, not just triangle count.

## Custom profile and material boundaries

Provide a list of internal stations, each with `at_m` (absolute axial
position from rail A), `offset_m` (signed normal offset: negative is
inward), optional `material_index` and optional `smooth` boolean.
Both original rails implicitly have zero offset. Axial coordinates are
nondecreasing; two consecutive equal positions create a vertical step.
The destination station supplies the material and smooth override for
the band ending there. Otherwise each original face's assignment is used.
A profile can contain multiple grooves/ridges, provided it stays inside
the existing belt and passes the topology and geometry checks.

Each new cross-section offsets the original polygon's supporting planes.
At each corner a miter satisfies the two adjacent plane offsets together.
The miter bound avoids arbitrarily large displacements at acute corners.
The tool retains original sharp-edge flags where corresponding edges
survive, propagates source transverse sharp flags along the new profile,
and marks sharp profile/outline turns by `crease_deg` (default 35).
Smooth flags alone do not guarantee identical surrounding split normals;
inspect transitions and use targeted normal repair where appropriate.

## Preservation, scope and gates

This is an independent editable copy of a static closed pre-UV mesh,
with no modifiers, custom normals, shape keys, constraints, animation,
vertex groups or unsupported attributes. The source is not changed.
All original vertices remain in their original positions. Unselected
faces keep their vertex lists, material assignments and smooth flags.
Face indices can change. The new topology needs its own UV/bake pass.

Reject mismatched rail cells, incomplete/forked/multi-row selections,
non-translated rails, excessive offsets/miters, collapsed or intersecting
cross-sections, invalid manifold/volume results, detected nonadjacent
triangle intersections or volume mismatch. Validate actual plane offsets
and compare the volume change with integrated cross-section areas.
This is not a wall-thickness certificate, a real separation into two
parts, a general curved-path groove cutter, or an undercut solver.
Open-ended seams, doubly curved belts and arbitrary multi-face patches
remain unsupported. Check backing geometry and clearance before use.

## Qualification

`blender -b --python-exit-code 1 -P tests/test_belt_detail.py` exercises
sharp and rounded enclosures at two resolutions, concave raised ridges,
rounded U grooves, selection tracing, measured floor/shoulder depths on
rotated and translated fixtures, source and unrelated-face preservation,
separate floor materials and negative controls. Synthetic construction
qualification, not a full bake or production asset visual approval.

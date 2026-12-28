# Local recessed details (0.43)

Refine an existing manufactured housing or panel with actual blind
recesses, chamfered openings, stepped seats, ledges and rounded lips.
This is a local face replacement, not a whole-part remesh or a new
asset-construction pipeline. Follow the Tsumiki-informed refinement
checklist in [REFERENCE_DRIVEN_PRODUCTION.md](REFERENCE_DRIVEN_PRODUCTION.md).

## Select the existing face

```python
from agentmesh.recess_detail import face_frame, recess_face, rounded_rectangle, circle, rounded_lip

frame = face_frame(housing, face_index, tangent=(1, 0, 0))
```

The selected face must be one strictly convex, planar n-gon on an
outward-oriented closed solid. The frame origin is its vertex mean; the
object-local tangent is projected onto the plane to define U, with V
chosen so U x V = outward face normal. The returned outline, origin,
axes and vertex IDs make placement explicit. Apply object scale before
using the API. Update the Blender view layer before the operation.

All outlines are authored in metre coordinates in this frame, and depth
is positive into the part. No global XY or front-face assumption.
Select a different tangent for a face whose normal is parallel to X.

## Add a stepped panel recess

```python
panel = {
    "outline": rounded_rectangle(.09, .055, .005,
                                center=(-.015, 0), quarter_segments=12),
    "stages": [
        {"offset_m": .001, "depth_m": .001},  # chamfer
        {"offset_m": .001, "depth_m": .003},  # vertical wall
        {"offset_m": .003, "depth_m": .003},  # shelf
        {"offset_m": .003, "depth_m": .005},  # inner wall
    ],
    "floor_material_index": 2,
}
```

Each stage's offset is cumulative inward perpendicular to the mouth
polygon's original straight edges, not a scale factor or incremental
shift. Depth is cumulative from the face plane. Increasing both creates
a chamfer, depth alone creates a wall, and offset alone creates a ledge.
The implicit initial stage is (0, 0). Offsets and depths must never
reverse, and collapsed offsets are rejected. This supports blind convex
pockets, not undercuts, through-holes, arbitrary concave outlines or
already triangulated multi-face patches. Rounded rectangle and circle
outlines approximate arcs with straight edges.

## Add counterbored seats and rounded transitions

```python
seat = {
    "outline": circle(.006, center=(.056, .025), segments=48),
    "stages": [
        {"offset_m": .0005, "depth_m": .0005, "material_index": 1, "smooth": True},
        {"offset_m": .0005, "depth_m": .002, "material_index": 1, "smooth": True},
        {"offset_m": .003, "depth_m": .002, "material_index": 1},
        {"offset_m": .003, "depth_m": .008, "smooth": True},
    ],
}
corrected, receipt = recess_face(housing, face_index, [panel, seat],
                                min_ligament_m=.003, min_floor_m=.003)
```

Stage material indices are existing mesh-linked material slots; no
automatic material creation. Omit them to use the selected face's
material. Stage `smooth` controls the newly added band only. Floors are
flat shaded; explicitly refine normals where needed. These are visual
fastener seats and blind pilot recesses, not mechanical thread designs.

For a smooth quarter-round mouth instead of a flat chamfer:

```python
stages = rounded_lip(.002, segments=12)
stages += [{"offset_m": .002, "depth_m": .006}]
```

This samples the requested quarter-circle in the normal section of each
edge, tangent to the face and the wall at its ends. Polygon corner
junctions are mitered; it is not a general CAD fillet or toroidal corner
solver. Increase outline and lip resolution independently for the
high-poly donor, and retain a simpler outline for the low-poly receiver.
Preserve the important silhouette and opening geometry; do not bake away
an aperture that must remain physically visible.

## Preservation and checks

The native Blender constrained triangulation replaces the face area
outside the pocket mouths, without inserting new boundary vertices.
The original mesh is unchanged. The returned independent object copy
preserves original vertex positions, untouched polygon vertex lists,
material assignments, smooth flags and existing sharp-edge flags.
Polygon indices may change. This operation is for static pre-UV meshes,
without custom normals, modifiers, shape keys, constraints, animation,
vertex groups or unsupported mesh attributes. It does not preserve an
existing baked atlas. Refine the source donor or pre-UV parent; regenerate
UVs/bakes if the runtime topology changes.

The gate checks convexity, face planarity, ligament clearance (conservative
separating-axis lower bound), sampled backing thickness, constrained
triangulation area and boundary incidence, closed positive-volume output,
nonadjacent triangle intersection detection, and removed volume against
integrated ring areas. Floor thickness uses inward rays at vertices,
edge midpoints and centers, conservatively applying maximum pocket depth
across the sampled mouth. These are not exact global thickness or collision
certificates. Keep backing geometry and real manufacturing constraints
in mind. Failed candidates are rejected, not silently clamped.

## Qualification

`blender -b --python-exit-code 1 -P tests/test_recess_detail.py`
checks two resolutions of one cabinet face with a stepped rounded panel
recess and two counterbores, measured ray depths and preservation of the
other faces and material assignments. The rounded-lip fixture checks
actual section sample positions. Negative controls cover overlapping
pockets, insufficient edge clearance and backing thickness, collapsed
offsets and undercut stages. Synthetic construction qualification only;
no new bake or real-asset visual approval is implied.

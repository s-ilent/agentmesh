# Smooth surfacing and organic construction

All direct array/API lengths are metres. Manifest lengths follow `units`.
The examples are authored designs rather than measured commercial objects.

## Smooth axial profile lofts

Manifest shape `smooth_loft` accepts `sections`, each row
`[z, center_x, center_y, radius_x, radius_y, exponent, twist_deg]`.
Z must increase. Exponent 2 is elliptical; higher values are squarer.
Twist is explicit continuous/unwrapped angle. Section parameters use
shape-preserving cubic Hermite interpolation, evaluated exactly at control
stations. End caps are planar; this is not a closed freeform NURBS loft.

Use `high_segments`, `low_segments`, `high_steps`, `low_steps` for independent
tessellation. Direct array API: `surfacing.profile_loft(sections, segments=48,
steps_per_span=8)`. The returned vertex/face arrays and control-ring indices
support subsequent construction. Large twist or sharp curvature still needs
physical surface inspection.

## Coons patches and physical shells

`coons_patch(rails, u_segments=24, v_segments=24)` returns positions, quad
faces, estimated vertex normals and continuous parameter UV coordinates.
`rails` contains four cubic Bézier control-point lists named `bottom`,
`top`, `left`, `right`, with coincident corners. Bottom/top run left to
right; left/right run bottom to top. The patch interpolates all four rails
exactly, not necessarily the adjacent patch tangents.

`patch_shell(rails, thickness_m, ...)` creates normal-offset skins joined
at their perimeter. Local orientation gates detect folded/collapsed caps.
Manifest shape `coons_shell` accepts `rails`, `thickness`, and independent
high/low segment counts. No global offset intersection certificate; keep
thickness sensible relative to curvature.

## Editable subdivision and organic branching

Inside Blender:

```python
from agentmesh.subdivision import cage, freeze
editable = cage("Housing", vertices, quad_faces, levels=2,
                creases=[(4, 5, .6), (5, 6, .6)])
low, low_report = freeze(editable, levels=1)
high, high_report = freeze(editable, levels=3)
```

`cage` creates a live native Catmull-Clark modifier on a closed all-quad
mesh. Creases identify original vertex pairs with weights in [0,1].
`freeze` creates checked static geometry and restores the source modifier
level. These are independent static outputs, not a guaranteed silhouette
match or bake pair. The manifest shape `subdivision_cage` accepts vertices,
faces, creases, high_levels and low_levels. Its output is static; the JSON
is the source cage definition. Use the direct API to retain live cages.

```python
from agentmesh.subdivision import branch_cage, freeze_branch
tree = branch_cage("Branch", positions, edges, radii, root=0, levels=2)
solid, receipt = freeze_branch(tree)
```

Connected acyclic skeletons use native Skin + Catmull-Clark. Each node
has two positive skin radii, not guaranteed final surface dimensions.
Move nodes or adjust radii for editable branching forms, organic handles
and roots. Tight branch junctions can produce invalid geometry; the freeze
checks topology, volume and nonadjacent triangle intersection pairs.
Manifest shape `branch_skin` accepts vertices, edges, radii, root and
high_levels/low_levels. Manifest output is static, with authored controls
retained in the resolved JSON. No rigging or general implicit surface CSG.

## Localized sculpt displacement

```python
from agentmesh.sculpt import sculpt_copy
candidate, report = sculpt_copy(
    source,
    [{"center_m":[0,0,0], "radius_m":.06, "amount_m":.008}],
    pins=[0,1], max_move_m=.01)
```

World-space Euclidean smooth radial falloff. Positive amount displaces along
area-weighted vertex normals; negative amount indents. Optional direction
vector gives a fixed displacement direction instead. Normals update each
stroke. Pins retain source positions. Reject excessive motion, normal
reversal and detected nonadjacent triangle intersections. Copies preserve
topology, UVs, groups and material slots; shape keys, custom normals and
modifiers are refused. Euclidean falloff may affect nearby disconnected
surfaces; this is not a full geodesic brush, dynamic topology or sculpt UI.

## Example and tests

```sh
python am.py build examples/smooth-surface-study.json ./model --blender /path/to/blender --model-only
python tests/test_surfacing.py
blender -b --python-exit-code 1 -P tests/test_subdivision.py
```

The example contains a grip, curved shell, creased subdivision housing and
branching form. These were construction-qualified in Blender 4.5.17;
the new surface examples are not full bake-qualified. All generated assets
and detailed logs belong in local output directories.

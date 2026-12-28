# Continuous patch strips and surface-aware deformation

All direct geometry lengths are metres. The existing manifest unit system
also supports millimetres.

## Bicubic patch strips

```python
from agentmesh.patch_network import join, sample, shell
nets, seam_report = join(control_nets, mode="c1", max_edit_m=.01)
vertices, faces, normals, uv, report = sample(nets, u_segments=16, v_segments=16)
vertices, faces, report = shell(nets, .003, u_segments=16, v_segments=16)
```

Each control net is a finite array of shape (4,4,3), indexed [v,u].
Adjacent patches share the right/left edge, with the same v ordering.
`join` averages shared boundary controls; C1 mode additionally matches
the adjacent first derivative control vectors. This gives parametric C1
continuity across the seam, not second derivative continuity or a
general arbitrary patch graph. `max_edit_m` limits correction of the
authored geometry. C0 mode only joins positions; its seam normals are
averaged for offsetting. `sample` checks derivative regularity at samples
and local triangle orientation; `shell` closes both skins at the perimeter.
No global offset/self-intersection certificate.

The `patch_strip` manifest primitive accepts `nets`, `mode`, `max_edit`,
`thickness`, `high_segments`, and `low_segments`. The manifest controls
remain editable JSON; generated output is static.

```sh
python am.py build examples/stitched-panel.json ./panel --blender /path/to/blender --model-only
```

The 0.32 host geometry passed; Blender qualification was completed in
0.33 with the restored runtime. Both shell resolutions, the connected
brush adapter and editable stitched-panel assembly passed. This is
construction qualification, not a new bake qualification.

## Surface-connected brushes

```python
from agentmesh.surface_deform import brush
out, report = brush(vertices, triangles,
    [{"seed": 40, "radius_m": .035, "amount_m": .004}],
    pins=[0], barriers=[(4,5)], max_move_m=.005)
```

Distance is shortest path on the current mesh-edge graph, approximating
intrinsic surface distance. It is not an exact continuous geodesic. Seed
IDs and barrier edges are explicit. Barriers remove graph connections,
not an automatic closed geometric cutting boundary. Optional direction
vectors override normal displacement. The brush preserves disconnected
components and fixed pins, rejects exceeded movement/orientation budgets,
and retains topology. The Blender adapter extends `sculpt_copy` with
`distance_model="edge_graph"` and the same stroke definitions; its
nonadjacent intersection check is not universal intersection proof.
The existing Euclidean mode remains default.

## ARAP deformation

```python
from agentmesh.surface_deform import arap
out, report = arap(vertices, triangles,
    handles={10: [.12, .02, .03]}, pins=[0,1],
    iterations=60, max_edge_strain=.15, max_move_m=.05)
```

This host SciPy solver uses local proper rotations and a global sparse
uniform-edge-weight solve. Handle values are **absolute target positions**
(unlike harmonic displacement vectors). Every connected component must
have a constraint. The optional displacement, edge-strain and area-ratio
budgets reject unacceptable candidates. Rotations may exceed 90 degrees;
no global inversion or self-intersection certificate is implied.
Use a sufficient iteration count and inspect energy and result geometry.

## Host command

`python am.py deform mesh.json constraints.json result.json`

Input mesh is a metre schema-1 triangle mesh. Constraint JSON:
- `method: "harmonic"` (default): existing displacement handles.
- `method: "arap"`: absolute handle positions, pins, iterations,
  max_move_m, max_edge_strain, min_area_ratio.
- `method: "brush"`: strokes, pins, barriers, max_move_m, min_normal_dot.

Outputs retain triangle indexing and contain positions and faces only;
do not expect the host mesh format to contain rig or UV data. The Blender
sculpt-copy API retains source mesh attributes, subject to existing
restrictions. No ARAP object wrapper is included yet.

## Qualification

`python tests/test_patch_deform.py` tests seam derivative equality, shell
thickness, disconnected-sheet isolation, barrier behavior, rotation and
bending constraints, and negative cases. Blender test source is
`tests/test_patch_deform_blender.py`. See compact current qualification.

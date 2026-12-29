# AgentMesh — modelling and node authoring

The core pipeline is retained. Use these general-purpose authoring tools
before UV processing. All direct geometry lengths are metres unless noted.

## Fast editable construction

```sh
python build_game_asset.py examples/curved-mount.json ./curved --blender /path/to/blender --model-only
```

`--model-only` creates editable HIGH/LOW objects, groups, pivots and
dimensions without requiring UVs or a bake. For qualified full-pipeline
examples omit this flag on `panel-module.json`, `service-opening.json`,
or `graph-panel.json`. The curved, CAD and smooth-surface fixtures now
have specific bake corrections described below. Structural bake checks
are not visual or Unity approval. No source or production asset is
modified by the modelling job.

## Curves and physical geometry

```python
from agentmesh import curves, primitives
p = curves.bezier([(0,0,0), (.05,0,0), (.10,.05,0), (.12,.08,.03)], 24)
tube = primitives.build("Cable", {
    "kind": "cable", "path": p.tolist(), "radius": .003,
    "low_segments": 12})
hip = primitives.roof("Roof", .8, 1.2, .3, style="hip")
```

`curves.resample` distributes points by arc length; `fit_circle` returns
fit residuals and optional equal angular spacing; `relax` smooths open
or closed loops, preserving open endpoints (may shrink loops).
`bezier`, `catenary` (equal-height endpoints, specified sag), and `helix`
generate paths. `sweep_mesh` uses parallel-transport frames with optional
section scales; `loft_mesh` connects equal-size corresponding rings.
Manifest `sweep`, `cable`, `loft`, `roof` primitives use the manifest's
units. `roof` supports rectangular hip/gable volumes. Native swept
solids use closed profiles and caps. Choose sufficient bend radius,
consistent section ordering and clearance; topology checks alone do
not guarantee a non-self-intersecting solid.

## Real CAD with CadQuery/OpenCascade

Optional host dependency: CadQuery (tested 2.8.0) and Trimesh.
No CAD dependency inside Blender. The native exact kernel creates STEP
solids, and exports independently tessellated high/low JSON meshes.

```sh
python tools/build_cad.py examples/cad-mount.json examples/cad-output
python build_game_asset.py examples/cad-mount-assembly.json ./mount --blender /path/to/blender --model-only
```

CAD dimensions are millimetres, including fillet, chamfer, hole and
tessellation tolerances. The adapter supports box, extrusion, loft,
spline sweep, edge fillet/chamfer selectors, drilled holes and cuts.
`examples/cad-loft.json` and `cad-sweep.json` demonstrate additional
kernel operations. `cad_mesh` or `mesh_file` shape references import
a relative `schema:1, units:"m"` mesh JSON into the editable assembly.
Choose high/low files independently, optionally verify `sha256`.
Generated CAD outputs are local. Tessellation is not equivalent to
optimized game retopology; inspect curved silhouette and aperture
alignment before projection. Volume error is reported.

## Profiles, insets and holes

```sh
python tools/build_profile.py examples/profile-aperture.json ./profile.json
```

Use `profiles.polygon`, `offset`, and `extrude` for accurate planar
profiles with holes. GEOS/Shapely handles polygon offsets and
constrained triangulation. The exported metre mesh imports using
`mesh_file`, with no need to install Shapely inside Blender.
Supports simple rectangular roofs separately, not a general skeleton
algorithm for arbitrary polygon roofs.

## Reusable procedural node graphs

```python
from agentmesh import nodegraph, primitives
tile = primitives.box("Tile", (.04, .04, .01))
tree = nodegraph.grid_instances()
nodegraph.modifier(tile, tree, {"Columns": 4, "Rows": 3})
```

`nodegraph.make(spec)` creates an editable Geometry, Shader or
Compositor group with typed inputs/outputs, nodes, explicit links,
allowed enum properties and defaults. Socket names, exact identifiers
or enabled-socket indices are supported. For JSON, use defaults as
pairs, e.g. `[[1, 2.0]]`, for numeric selectors. Graph source is saved
on the group. No arbitrary expression evaluation or implicit node
selection. `array_group`, `grid_instances`, `grain_group` are reusable
starting points; the existing OmooNodes and NodeToPython adapters remain.

`examples/graph-panel.json` is a full baked-material example. Its
material definition contains `graph.spec`, optional input defaults,
`position_input` for metric local coordinates, and `outputs` mapping
group sockets to Principled Base Color/Roughness/Metallic. Existing
material recipes, supplied graphics and stamps compose with this
workflow. It is not yet a full procedural texture authoring environment.

## Spatial placement and inspection

```python
from agentmesh.spatial import snap, choose_pose, convex_proxy
# snap(source_socket_local, target_socket_world) returns object pose.
# choose_pose(footprint, z_interval, room, obstacles, candidates,
#             margin=.05) returns first valid ranked pose.
```

`spatial` supports rigid socket mating, convex projected footprints,
vertical-prism collision/clearance, ranked placement candidates,
convex hulls and oriented bounding boxes. The prism model is exact for
vertical extruded footprints, conservative when proxies are used for
arbitrary geometry; not a general 3D collision solver.

`mesh_inspect` runs inside Blender: evaluated-world triangle arrays,
BVH intersection pairs, sampled inward-ray thickness, vertex angle
defect, and nearest-surface vertex attribute interpolation with
explicit distance tolerances and barycentric correspondence. It does
not guarantee global minimum thickness, detect all containment cases
or solve seam-aware attribute transfer. The original meshoptimizer,
native booleans, UV and baking tools are unchanged.

## Evidence and reproduction

- `blender -b --python-exit-code 1 -P tests/test_model_authoring.py`
- `blender -b --python-exit-code 1 -P tests/test_mesh_inspect.py`
- `python tests/test_cad_spatial_profiles.py`

See `model-authoring-qualification.json (historical; see reports/history.json)`. Native sweeps, cable
paths, lofts and roofs passed closed-solid diagnostics. CadQuery solids,
mesh tessellation, profile apertures, placement and mesh inspection
were tested. Geometry arrays were evaluated; compositor graph creation
was tested only. A full graph-material bake and export passed. Curved/CAD
coverage corrections are documented below. No generated assets bundled.

## Projection coverage on curved and CAD surfaces

The selected-to-active bake checks every geometry-derived occupied
texel centre against a measured donor hit. A miss is still a failure.
If the native atlas has a miss, a direct emission bake of the receiver
distinguishes a rasterization discrepancy from a missing donor projection.
Only if all missing centres are absent from the direct receiver raster
may the native builder try a bounded whole-chart translation before baking.
The offsets are at most 0.25 texel per axis; each candidate is re-rasterized
and measured against the actual donor. No pixels are filled to pass coverage,
and UV1, geometry and external packing candidates are not modified.
The raw stage receipt records the alignment, and the host finisher still
checks continuous UV validity and zero missing centres.

CAD uses Blender's averaged cage when `bake.use_cage` is true. All
projected maps use the same cage setting. The CAD mount explicitly enables
it; the smooth study uses a 4 mm extrusion and 12 mm ray distance to
reach the independently tessellated/subdivided donor. These are
fixture-specific settings, not new global projection distances. Do not
increase the ray distance blindly: validate isolation and inspect the
normal/material correspondence. The default for direct stage calls is
unchanged; opt in to `align_raster=True` when chart motion is acceptable.

The full `qualify --bake` suite includes curved-mount, smooth-surface-study
and CAD mount, generating the latter's high/low mesh inputs in scratch.
It also includes a negative control for a displaced donor. See
[the remediation receipt](../reports/qualification-curved-bakes.json)
for the previous local measurements and remaining verification limits.

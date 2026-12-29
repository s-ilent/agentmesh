# Organic retopology and normal-map baking

Use CurioMesh's original Auto and Apply commands, then compose its original
normal-map bake with uvunwrap's verified UV layout. Keep the original
donor and separate editable quad receiver; triangulate a copy for baking
and runtime delivery. The tested workflow is deliberately normal-only.

For a workspace provisioned with the original verified CurioMesh archive:

```sh
python am.py setup acquisition.zip workspace --specialist-only --extra-toolkit CurioMesh
python am.py uvunwrap uv-runtime --fetch
python am.py --workspace workspace exec /path/to/blender -b --factory-startup --python-exit-code 1 -P examples/curiomesh_organic_bake.py -- model.obj organic-output --uv-runtime uv-runtime
python examples/audit_curiomesh_organic.py organic-output
```

Use one static mesh in OBJ or GLB, and a fresh output directory. The example
normalizes the imported working copy to a 0.4 m maximum dimension for its
physical bake scale. Set scale deliberately for your actual asset. The
default 512-square bake can be changed to 1024 with `--resolution 1024`.
The script uses a neutral receiver material and does not transfer existing
source color, skin weights, or shape keys. It preserves the input file and
working donor geometry.

The original source-archive collector failed on CurioMesh's locked tar in
[run 52487580213](https://github.com/s-ilent/agentmesh/actions/runs/52487580213).
No lock was changed. As a separately identified qualification route,
[the workflow](../.github/workflows/curiomesh-organic.yml) checks out the
exact pinned Git commit and verifies its tree SHA and clean status. It
passes the explicit source directory to the existing addon loader, not a
forged workspace receipt. Use the original verified archive for offline
setup, or reproduce the explicit Git route in that workflow.

## Verified execution

[Run 52488109476](https://github.com/s-ilent/agentmesh/actions/runs/52488109476)
used the public Spot model by Keenan Crane, retrieved from the pinned
[common 3D test models collection](https://github.com/alecjacobson/common-3d-test-models/blob/8a4f8642acaf43f9cd7b67858a1502e1055ef202/data/spot.obj).
No model data is redistributed in the source archive.

The original Auto command reduced 5,856 triangles to 850 quads (1,700
runtime triangles), retaining closed topology. Sampled bidirectional
95th-percentile distances were 1.28 and 1.18 mm at the 400 mm working scale.
The original automatic CurioMesh bake passed image creation but its
exported UVs had 44 overlapping triangle pairs and 4 outside triangles.
That candidate was rejected. The revised workflow applies the
shortest-diagonal triangulation to a separate runtime copy, carries the
quad IDs into uvunwrap, and feeds its 32-chart, 512-square atlas to
CurioMesh's original `textures.bake_detail` API. The bake did not
change the supplied UVs. Actual exported GLB has 1,700 triangles,
explicit tangents, one connected normal texture, 46.67% UV occupancy,
and zero overlaps, degenerate or outside triangles.

Outputs: `organic.blend` (donor, editable quad mesh, baked runtime copy),
`organic.glb`, `normal-0.png`, command replies and report. The normal
map was checked for finite nonconstant pixel data, packed and connected.
No rendered visual comparison, actual ray-hit coverage, animation, full
PBR transfer, or native Turbo/GPU performance is certified. The sampled
surface distances are not exact Hausdorff bounds. See
[receipt](../reports/qualification-curiomesh-organic.json).

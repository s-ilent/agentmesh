# Rigid surface registration (0.33)

Align complete approximately matching metric surfaces without requiring
matching vertex indexing or tessellation. This is a rigid (rotation and
translation) solver, not similarity-scale or nonrigid registration.

```sh
python am.py register source.json target.json ./alignment --max-distance-m .001
```

Both inputs use the existing schema-1 metre triangle mesh format. Source
and target remain unchanged. The output directory contains `aligned.json`
and `registration.json`. The latter includes a source-to-target world-space
4x4 matrix, bidirectional surface error and sampled coverage, and competing
pose information.

## Host API

```python
from agentmesh.registration import register, landmark_pose, correspondence
M, report = register(sp, sf, tp, tf, max_distance_m=.001,
                     min_coverage=.98, samples=768)
```

Area-integrated triangle moments supply principal-axis hypotheses. Proper
orientation permutations are ranked by a fast sampled score; the best
candidates undergo trimmed bidirectional point-to-surface ICP with a
proper Kabsch rotation. Closest triangles are searched using centroid
distance bounds grouped by triangle radius, not the nearest-centroid
approximation. The second sample set used for selection and qualification
is separate from refinement samples, but not a post-selection holdout.
The distance/coverage gate is sampled, not an exact Hausdorff bound.
Large meshes, uneven triangles and many candidates can be costly; start
with modest sample counts and use an explicit initial pose when available.

Provide `--initial matrix.json` (a JSON 4x4 array) or `initial=M` to refine
a known proper rigid pose. `landmark_pose(source_points, target_points)`
estimates such a pose from explicit paired noncollinear landmarks.
A supplied pose bypasses the automatic ambiguity search. Even without
an initial pose, ambiguity is tested only among the refined hypotheses;
symmetry, repeated principal eigenvalues, partial overlap, significant
shape differences and local minima may defeat the method. Never infer
global uniqueness or automatically accept a symmetric alignment. Resolve
such cases with known landmarks and physical constraints. No scale,
reflection, articulated or deformable registration.

`correspondence(source_vertices, source_faces, target_points,
max_distance_m=...)` returns closest point, source triangle index,
barycentric coordinates and distance for each query. It is a geometric
correspondence primitive, not an automatic UV/normal/rig transfer. Use
the prior part-aware and chart-aware transfer tools for semantic labels
and seams; review normal orientation and overlap.

## Blender bridge

```python
from agentmesh.registration_blender import export_mesh, aligned_copy
export_mesh(source, "/tmp/source.json")
export_mesh(target, "/tmp/target.json")
```

Run the host registration separately (SciPy/Trimesh host environment).
Read the accepted matrix from the report, then in Blender:

```python
import json
from agentmesh.registration_blender import aligned_copy
M = json.load(open("/tmp/alignment/registration.json"))["matrix"]
aligned = aligned_copy(source, M)
```

The new independent copy retains local geometry and mesh attributes;
the original remains unchanged. The matrix acts in world space.
The copy adapter requires a static mesh without modifiers, shape keys,
animation or constraints; evaluate/freeze such geometry explicitly
before alignment. Export uses evaluated world triangles. Match the
exported source to the object being transformed.

## Tests

`python tests/test_registration.py` tests different triangulations,
known rigid pose, noisy initialized refinement, exact nearest queries
against exhaustive search, barycentric interpolation, symmetry, scale
mismatch and reflected/distant negative controls. The Blender bridge
test takes a fresh output directory after `--`:

`blender -b --python-exit-code 1 -P tests/test_registration_blender.py -- /tmp/bridge-test`

No generated geometry, runtime binaries or detailed logs are bundled.

For local nonrigid proportion fitting after alignment, see
[Nonrigid fitting](NONRIGID_FITTING.md) and `am.py fit`.

# Nonrigid surface fitting (0.34)

Fit approximately aligned meshes to different proportions or observed
surfaces without replacing their topology. The new solver alternates
closest-point observations with a local/global ARAP regularizer. It uses
uniform edge weights, proper local rotations, a sparse solve, robust Huber
weights and bounded backtracking. It does not require corresponding vertex
indices or matching triangulation. Rest and target are in the same metric
frame; use rigid registration or explicit landmarks first when necessary.

## Host CLI

```sh
python am.py fit source.json target.json settings.json ./fitted
```

Both meshes use schema 1, units `m`, `vertices` and triangle `faces`. A
settings file might contain:

```json
{
  "max_correspondence_m": 0.025,
  "max_distance_m": 0.0015,
  "max_move_m": 0.02,
  "max_edge_strain": 0.2,
  "pins": [0, 8],
  "iterations": 25,
  "rigidity": 0.3,
  "mode": "complete"
}
```

Pins hold source positions exactly; optional `handles` maps vertex index
strings to absolute world-space metre positions. Landmark displacements
are initialized by a harmonic solve per constrained component. Set
`normal_dot_min` to filter incompatible face orientations, `huber_m` for
robust observation weights, and `min_area_ratio` / `min_normal_dot` for
local deformation checks relative to rest. Iterations stop at a small
maximum update or when no budget-compliant backtracking step exists;
final coverage must still pass. `rigidity` controls the strength of the
ARAP edge term relative to the data term (discretization dependent).
`reverse_samples` and `validation_samples` are per-part surface sample
counts. Increase them when small features matter. No guarantee of global
convergence or exact continuous surface coverage is implied.

### Complete and partial observations

`complete` uses source-vertex-to-target surface observations and reverse
area-sampled target-to-source observations with barycentric data terms.
Both directions must pass independent sampled coverage on every part.
`partial` uses only reverse observations; target-to-source coverage is
required, source-to-target coverage is reported but not gated. This avoids
forcing unobserved source geometry onto a partial target. Anchor unobserved
regions where their original geometry matters. Regularization can still
move them; this is not a missing-surface reconstruction method.

Optional `source_parts` and `target_parts` are per-triangle integer labels
with identical label sets. Source parts must have separate vertex sets.
Each label searches only its matching target. The labels are explicitly
provided, not inferred. Every source connected component needs compatible
observations or a hard constraint. Target observations are limited by
normal and correspondence distance checks; there is no semantic or
symmetric registration guarantee.

The output `fitted.json` preserves source triangle indexing. `fit-report.json`
records both directions before/after, movement/strain/area/orientation
budgets, hard constraints, iterations and source/target file hashes.
Host output contains positions and triangles, not UVs or rig data.

## Blender round-trip

```python
from agentmesh.registration_blender import export_mesh
export_mesh(source, '/tmp/source.json')
export_mesh(target, '/tmp/target.json')
# Run am.py fit in the host Python environment, then:
from agentmesh.nonrigid_blender import fitted_copy
candidate, report = fitted_copy(source, '/tmp/source.json', '/tmp/fitted')
```

The adapter verifies exported source identity, unchanged world geometry
and indexing before applying the fitted positions to an independent copy.
UVs, material slots, vertex groups and original local mesh topology are
retained. It refuses modifiers, shape keys, custom normals, animation,
constraints and mirrored transforms. It checks for nonadjacent triangle
intersections using Blender BVH. This does not certify all self-intersections
or collisions against another mesh. For posed clothing, freeze an explicitly
selected pose and use the previous weight-transfer and cloth workflows;
this release is not an automatic pose-aware garment fitting system.

## Tests

`python tests/test_nonrigid.py` tests a domed panel with independent target
tessellation, partial observations, separated semantic parts, exact
landmarks and five negative controls. `python tests/test_nonrigid_bridge.py
/path/to/blender /tmp/nonrigid-test` exercises actual Blender export,
host CLI fitting and Blender copy/attribute preservation. The source object
is unchanged, and changed source geometry is rejected. These are synthetic
qualification fixtures, not production garment or bake approval.

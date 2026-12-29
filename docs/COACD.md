# Approximate convex decomposition with CoACD

The pinned Simple Collider source archive already contains a native CoACD
1.0.11 executable for Linux x86-64. It is extracted by the normal setup
command, even without --native. No extra download, Blender addon registration,
compiler or Python coacd package is needed for this backend.

Use the ordinary workspace command:

```sh
python am.py setup acquisition.zip ./workspace
python am.py --workspace ./workspace doctor --require coacd-cli
python am.py --workspace ./workspace coacd-collision mesh.json ./colliders --max-hulls 24 --max-vertices 256
```

The bridge checks platform, executable permissions and the exact SHA-256 of
the executable inside the trusted, provisioned Simple Collider workspace.
The setup archive digest is unchanged. The binary is not redistributed in
this repository. macOS/Windows versions in the upstream archive have not
been tested; this bridge rejects those platforms rather than substituting
an unsupported path.

## Contract

The input is the standard AgentMesh triangle mesh JSON, with schema 1,
units "m", vertices as Nx3 and integer triangle indices as Mx3. Supply an
outward, closed, consistently wound, nondegenerate solid. The source mesh is
not changed. The bridge uses CoACD's own decomposition executable; it does
not implement an alternative decomposition algorithm. Input must not
self-intersect. Topology checks are not a proof of absence of self-intersection.

Use a fresh output directory. The command writes separate hull-NNN.json
meshes, collision-report.json, the raw native OBJ output and execution log.
Import the separate hulls using the existing mesh_file assembly path.
Each output hull must be convex, watertight, outward-wound, positive-volume
and within the specified hull/vertex budgets. No merging by material or
welding across hull boundaries is performed. A failed candidate is rejected;
raw diagnostics are retained in the fresh output directory if execution began.
Do not import raw failed output.

The default threshold of 0.05 is CoACD's normalized approximation
parameter, not metres or a certified geometric error limit. Defaults:
32 hulls, 256 vertices per hull, 60 MCTS iterations, seed 42, 2 threads,
120-second subprocess timeout. See --help for overrides. This bridge
deliberately does not enable manifold preprocessing or the separate
decimation stage: the input is already closed, and over-budget hulls are
rejected rather than silently simplified. Hull order can vary even for a
fixed seed, so hull indices are not stable semantic identifiers.

Use the original exact polyhedral collision solver for small suitable
planar solids. CoACD is an approximate alternative particularly useful
for curved meshes whose supporting-plane arrangements would be expensive.
Check application-specific budgets, coverage, clearance, and collision
behavior independently. Summed hull volume includes overlap; neither it
nor the normalized threshold guarantees exact partitioning or absence of
gaps. Do not interpret the output as a certified exact collision envelope.

For direct host Python:

```python
from agentmesh.coacd_cli import decompose
result = decompose(vertices, faces, "./fresh-hulls", max_hulls=24)
pieces = result["pieces"]
```

## Reproduction

```sh
python am.py --workspace ./workspace exec python tests/test_coacd_cli.py ./coacd-test
```

The upstream executable was run on an extruded L profile and a curved
torus. All output hulls pass topology and convexity checks. Sampled source
vertices and triangle centres have maximum positive supporting-plane
violations below 0.033 mm for these fixtures. Selected clearance points
in the L-shaped recess and torus opening remain outside every hull.
These are sampled diagnostics, not certified distance bounds.

The test checks repeated unordered triangle geometry, rejects open
input, an impossible vertex budget, cross-hull OBJ references and an absent
backend. Raw OBJ ordering varied between repeated runs; the geometric
sets matched. See [qualification](../reports/qualification-coacd-cli.json).

The separately researched CoACD 1.0.14 Python wheel and py_straight_skeleton
are still unacquired; this integration uses the actual already-acquired
1.0.11 executable instead. No CAD Sketcher addon qualification is claimed:
the acquired 0.32.2 manifest requires Blender 5.0, although it includes
SolveSpace Python wheels that can be evaluated independently.

The bundled CAD Sketcher SolveSpace wheel has since been qualified for direct host constraint solving; see [SOLVESPACE.md](SOLVESPACE.md). The Blender addon remains unqualified.

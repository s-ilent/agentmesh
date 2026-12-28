# AgentMesh 0.28 — polyhedral collision, concave orthogonal roofs, setup

## Convex collision partition for low-complexity polyhedra

```sh
python tools/build_polyhedral_collision.py mesh.json ./colliders
```

Input is a closed outward triangle mesh in metres (`schema:1`, `units:"m"`,
`vertices`, `faces`). `agentmesh.polyhedral_collision.decompose` partitions
the source convex hull by its distinct supporting planes using SciPy/Qhull,
classifies interior cells by oriented solid angle and optionally merges
adjacent cells when their union is convex. The output consists of individual
closed convex mesh files and a report. This is not a bounding-box-only or
prismatic approximation: inclined surfaces and non-prismatic concavities
are supported.

The final oriented exterior coverage is compared plane-by-plane to the
original surface using Shapely. The sum of hull volumes must match the
source. Same-orientation overlap and source overlap are audited. Results
are numerical, not exact-arithmetic certificates. The solver requires a
valid closed outward manifold input, and it does not independently prove
absence of all source self-intersections.

Use explicit budgets (`--max-planes`, `--max-cells`, `--max-hulls`) and
inspect hull count in the target application. Default 48 planes, 512
arrangement cells and 64 output hulls. `--no-merge` preserves raw cells.
Arrangement complexity can grow rapidly with the number of distinct
support planes; this is not a practical dense-curved-mesh CoACD substitute.
Use the earlier prism and orthogonal box solvers for those restricted
inputs. Do not silently substitute a convex hull when decomposition fails.

## Concave orthogonal equal-pitch roofs

```sh
python tools/build_roof.py examples/orthogonal-courtyard-roof.json roof.json --mode orthogonal
```

`outline_m` and optional `holes_m` describe a valid orthogonal footprint
in metres. Every edge must be horizontal or vertical in the local XY
plane. `pitch_deg` sets a common roof slope; optional `base_z_m` places the
eaves. The roof models the inward orthogonal wavefront using piecewise
affine distance to boundary segments. The normalized arrangement uses a
small precision grid; topology and area are checked against the original
footprint. The output is a closed solid with flat underside and zero
height at eaves. Five independent horizontal-section comparisons against
mitred inward offsets and the topology/volume checks gate results.
L/T-shapes and courtyard footprints are qualified. This is not a general
straight skeleton for arbitrary concave polygons.

The previous default `--mode convex` remains available for convex polygons
with arbitrary edge angles. Both mesh outputs import through `mesh_file`
in an editable assembly. Collision pieces can also be imported as separate
parts; keep them separate from visual geometry when assembling the scene.
Use `--model-only` to construct editable assemblies without UV/bake.
The new examples are construction-qualified, not new runtime bake examples.

## Setup and dependency checks

In a fresh compatible host Python environment, the direct tested package
versions are listed in `config/requirements-host.txt`. This is a direct-version
list, not a complete transitive dependency lock. Optional authoring
dependencies are listed separately in `config/requirements-authoring-optional.txt`.
Provision Blender 4.5 LTS separately (tested 4.5.17 Linux x86-64).
For native helpers and optional uvunwrap, use the original verified
acquisition instructions in ADVANCED_WORKFLOWS.md.

```sh
python -m pip install -r config/requirements-host.txt
python -m pip install -r config/requirements-authoring-optional.txt
python agentmesh_doctor.py --blender /path/to/blender
```

The doctor reports imports, versions, the required Shapely constrained
triangulation API and Blender version. Import availability is not functional
qualification. The wider regression runner tests actual execution:

```sh
python qualify_agentmesh.py ./qualification --blender /path/to/blender --bake
```

Omit `--bake` for faster construction tests. Omit `--blender` for host-only
checks. This is a selected general-purpose suite, not all historical
specialist fixtures. It requires the optional CAD and reference authoring
dependencies for the corresponding host tests. Every test runs separately,
logs to the requested fresh directory and reports nonzero exits or
timeouts. The runner does not alter old qualification reports or production
assets. Two ordinary native PBR bake examples are included with `--bake`.

## General external geometry backends: acquisition pending

`config/geometry-backend-candidates.json` records upstream release metadata,
exact filenames and published SHA-256 digests for py_straight_skeleton
0.1.0 and CoACD 1.0.14 (Linux x86-64). These packages are not bundled,
installed or execution-qualified. The download route available here did
not yield the wheel bytes. Their upstream APIs were reviewed for planning,
not represented as working AgentMesh integrations. Acquire them in an
authorized connected environment, inspect their provenance/licensing,
and verify the bytes before installing into an isolated host environment:

```sh
python tools/verify_geometry_wheels.py /path/to/wheelhouse
```

This command checks identity, not security or successful installation.
The general backends remain unqualified until actual independent execution
and geometry validation. Do not infer general straight-skeleton or
dense-mesh decomposition coverage from the built-in restricted solvers.

## Evidence

`tests/test_polyhedral_roofs.py` exercises a non-axis-aligned stepped concave
solid with an opening, a sloped concave roof, three orthogonal roof
footprints and budget/invalid-input controls. The generated courtyard and
collision parts also passed native editable Blender import. See
`polyhedral_roofs_qualification.json (historical; see reports/history.json)` for historical evidence identity. See the current compact qualification for the selected general-purpose interoperability suite.

## Acquired CoACD alternative

The Simple Collider acquisition contains the native CoACD 1.0.11 executable. Its Linux x86-64 direct bridge is now tested on planar and curved concave solids; see [COACD.md](COACD.md). This does not qualify the separately researched 1.0.14 Python wheel or straight-skeleton package. Use the exact solver above where appropriate.

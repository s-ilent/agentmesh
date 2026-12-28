# AgentMesh 0.23 — mesh editing, collision, procedural patterns and materials

Build models first. Use the existing model authoring and asset pipeline for
construction, UVs, baking and export. These are additional reusable tools,
not a replacement for the user's modelling decisions.

## Mesh editing and retopology

Inside Blender 4.5:

```python
from agentmesh.mesh_edit import repair, remesh

fixed, report = repair(source, weld_m=0.00001,
                       fill_holes_max_edges=4)
candidate, report = remesh(fixed, mode="quad", target_faces=500,
                           max_error_m=0.001)
```

`repair` welds close vertices, removes degeneracy and loose vertices,
recalculates normals, and optionally fills boundary loops up to a specified
edge count. `remesh` uses native QuadriFlow (`mode="quad"`) or voxel
remeshing (`mode="voxel", voxel_m=...`). Both create separate copies and
leave the source unchanged. A single source material is preserved.
The pre-UV input guard refuses modifiers, shape keys, UV layers, vertex
groups, custom normals, color/unsupported attributes, multiple materials,
nonrigid transforms and empty material slots. Intentional sharp features
may change: inspect output, don't silently accept it.

Remesh reports include actual triangle count, closed-topology diagnostics,
and two-way nearest-surface distances at vertices, edge midpoints and
triangle centroids. `max_error_m` rejects a candidate exceeding this
sampled budget. It is not an exact Hausdorff bound, a proof of matching
topology, or automatic retopology approval. Run separately on logical
parts, and keep the original if the candidate loses important details.
Use existing `mesh_inspect` for thickness/overlap/attribute correspondence
and existing meshoptimizer for seam-aware simplification.

## Constrained deformation

Host Python with SciPy:

```python
from agentmesh.deform import harmonic

# Mesh positions are metres; vertex IDs must be from this exact mesh.
positions, report = harmonic(vertices, triangles,
    handles={10: [0, 0, .02], 11: [0, 0, .02]},
    pins=[0, 1, 2], max_displacement_m=.025)
```

Solves harmonic displacement via a sparse graph Laplacian. Every connected
component needs a fixed pin or handle. Handles are displacement vectors,
not absolute target positions. Pins stay fixed. Reject degenerate triangles,
normal reversals (including >=90-degree rotations) and exceeded displacement
budget. Intended for controlled small-to-moderate edits, not large rotations,
ARAP or cloth simulation. Self-intersections are not automatically certified.
Optional command-line interface:

```sh
python tools/deform_mesh.py source-mesh.json constraints.json deformed.json
```

Mesh input uses `schema:1`, `units:"m"`, `vertices`, `faces` (triangles).
Constraints contain `handles` (object of vertex index strings to vectors),
`pins`, and optional `max_displacement_m`. Closed output meshes can be
imported with `mesh_file` in an assembly manifest. Open surfaces require
direct mesh construction; the solid builder intentionally rejects them.

## Exact prismatic collision decomposition

```sh
python tools/build_collision.py examples/profile-aperture.json ./collision
```

Uses the supplied planar region with holes, constrained Delaunay
triangulation, and deterministic convex merging. Every piece is a closed
convex extruded prism. Union and overlap area and volume are audited
against the original. The output directory contains individual metre-mesh
JSON pieces and a report; use as separate collision geometry, not visual
mesh. `max_vertices` limits polygon vertices per cross-section.
This is useful for walls, platforms, rooms, frames, extruded furniture and
other prismatic geometry. General 3D concave shape decomposition (CoACD)
is still missing; use the previous convex hull/OBB tools where sufficient.

## Editable procedural geometry

```python
from agentmesh import nodegraph, patterns
nodegraph.modifier(tile, patterns.radial_instances(),
                   {"Count": 12, "Radius": .2})
nodegraph.modifier(carrier, patterns.face_instances(),
                   {"Motif": motif, "Scale": (1., 1., 1.)})
nodegraph.modifier(edge_network, patterns.wire_lattice(),
                   {"Radius": .003, "Sides": 8})
```

Radial patterns align local X outward; face motifs align local Z to the
captured face normal, preserving supplied object-local orientation around
that axis only to the extent defined by Blender's align node. Face motifs
reserve the temporary attribute `agentmesh_pattern_face_normal`. They
replace carrier geometry with realized motifs. Use a separate carrier if
the original surface is needed. Wire lattice turns mesh edges into capped
tubes; connected strands may intersect at junctions and are not a welded
solid. Review actual scale, intersections and topology before export.

`nodegraph.make(spec, groups={"grain": existing_group})` allows explicit
nested group references through node rows `{"id":"g","type":"ShaderNodeGroup",
"group":"grain"}`. Group tree type must match. Node outputs remain checked.

## Layered procedural materials

Add `layers` to a manifest material definition (alongside recipe/graph).
Each layer defines a metric mask (`noise`, `cells`, `weave`, `brick`),
a clamped `range`, `opacity`, and any combination of `color`, `roughness`,
`metallic`, and `relief_m`. Color is linear RGB; the shared mask blends
the individual Principled channels and composes bump onto the existing
normal input. Order matters. Local XY is the plane for weave and brick
patterns; adjust object or mapping frame if needed. These are artistic
masks, not physically calibrated wear simulations.

```json
{
  "recipe": "powder_coat",
  "layers": [
    {
      "mask": {"kind": "noise", "period_m": 0.016,
               "stretch": [1, 2, 1]},
      "range": [0.3, 0.7],
      "opacity": 0.9,
      "color": [0.18, 0.32, 0.42],
      "roughness": 0.34,
      "metallic": 0.15
    },
    {
      "mask": {"kind": "weave", "period_m": 0.006},
      "range": [0.25, 0.9],
      "opacity": 0.6,
      "roughness": 0.77,
      "relief_m": 0.000025
    }
  ]
}
```

Run `python build_game_asset.py examples/layered-panel.json ./layered
--blender /path/to/blender` (one line). Existing source graphics remain
composited over the result. Full four-channel bake and GLB audit passed
with noise and weave masks; cell and brick groups were constructed but
not individually bake-qualified. No new GPU or external texture generator
dependency.

## Qualification

- `blender -b --python-exit-code 1 -P tests/test_mesh_patterns.py`
- `python tests/test_collision_deform.py`
- `mesh-pattern-material-qualification.json (historical; see reports/history.json)`

Native QuadriFlow candidate: 960 -> 358 triangles, 1.636 mm maximum
sampled distance on a 100 mm-diameter sphere. Voxel candidate: 3996
triangles, 0.477 mm sampled distance (not a simplification).
Closed topology and single material preserved, negative distance-budget
and pre-UV controls passed. The concave holed prism decomposed into four
convex pieces, exact measured footprint union, 0.072 m³ total volume.
Harmonic test moved handles 40 mm with zero constraint error. Radial,
face-aligned and wire patterns evaluated in Blender. Layered material
bake covered 198216/198216 expected samples and exported successfully.
The preceding construction, authoring and inspection tests also passed.

No production repo changes. Do not infer runtime approval for remeshed
candidates, general convex decomposition, or full material parity.

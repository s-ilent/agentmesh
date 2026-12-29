# Reusable procedural shader graphs with NodeToPython

The original NodeToPython addon can convert authored shader groups, including
nested dependencies, into readable Python code. This is useful for retaining
reusable material recipes in source control rather than only in binary blends.

```sh
python am.py sources collect acquisition.zip NodeToPython --profile selected --fetch
python am.py setup acquisition.zip workspace --specialist-only --extra-toolkit NodeToPython
python am.py --workspace workspace exec /path/to/blender -b screen.blend --python-exit-code 1 -P examples/nodetopython_surface.py -- export finish-output
AGENTMESH_SRC="$PWD" /path/to/blender -b screen.blend --python-exit-code 1 -P examples/nodetopython_surface.py -- rebuild finish-output
```

Use the screen from the Tissue example, or specify an existing mesh object
with `--object NAME` in a scene with a camera. The two phases use identical
input scenes. The example constructs an anisotropic procedural metallic
finish with a nested grain field, exports with the original addon, then uses
the generated function without loading NodeToPython. Refine the reconstructed
group's exposed roughness, tint, texture scale or relief sockets, rather than
rebuilding the material manually. Generated code is executable Python: inspect
it before use and only execute trusted outputs. Respect upstream licensing.

## Verified execution

[Run 52471456015](https://github.com/s-ilent/agentmesh/actions/runs/52471456015)
used the actual curved screen from the Tissue workflow. The pinned
NodeToPython 4.3.0 exported a seven-node finish and a five-node nested grain
group. A fresh Blender 4.5.17 process rebuilt the generated code with no
exporter loaded. The node, link and interface signatures matched and rendered
RGB pixels were identical. Editing the roughness input from 0.28 to 0.66
produced a mean absolute normalized RGB difference of 0.03495; mesh position
and face-index hashes stayed identical.

For direct function use, create the generated dependencies before the parent.
The generated functions take a dictionary mapping each dependency function
to its reconstructed node-group name; follow the generated operator's
dependency ordering. The example demonstrates this without altering upstream
code. See [qualification receipt](../reports/qualification-nodetopython.json).

Procedural shader graphs must be baked separately for game-engine runtime use.

## Editable geometry assembly recipes

Use the same upstream exporter for Geometry Nodes, with the original
`scene.ntp_geometry_node_group_slots` collection rather than the shader slots.
The example imports the positive half of the [CAD sectioning workflow](TRIMESH.md),
makes a reusable component rail with a nested pitch group, exports original
Python, and reconstructs the editable modifier in an independent Blender process.

```sh
python am.py --workspace workspace exec /path/to/blender -b --factory-startup --python-exit-code 1 -P examples/nodetopython_geometry.py -- export section-output/low/positive.glb rail-output
/path/to/blender -b --factory-startup --python-exit-code 1 -P examples/nodetopython_geometry.py -- rebuild section-output/low/positive.glb rail-output
```

The input is a single geometry-only component mesh. The graph takes geometry
from the modifier input rather than referencing a particular object datablock.
Modify its Count and Pitch sockets; keep the original mesh and editable
modifier in the saved blend. Use evaluated export for the realized geometry.

[Run 52481719474](https://github.com/s-ilent/agentmesh/actions/runs/52481719474)
passed on Blender 4.5.17 LTS with the pinned NodeToPython source. The six-node
assembly group and three-node nested group reconstructed with matching
node, link and socket signatures. The evaluated three-component assembly
had identical position and triangle-index hashes before and after code
export; changing count from three to five and pitch from 30 to 35 mm
increased the rail span from 80 to 160 mm. Source geometry stayed unchanged.
The exported GLB was independently reimported with 12,760 triangles and
the expected world-space bounds. See [qualification receipt](../reports/qualification-nodetopython-geometry.json).

Only the tested nested geometry group, modifier and realized export are
qualified. Simulation/repeat zones, external object dependencies, compositor
graphs, UV/material transfer and full arbitrary-node coverage are not claimed.
The example is a pre-bake modelling operation, not a runtime optimization.


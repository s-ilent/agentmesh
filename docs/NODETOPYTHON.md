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

Geometry-node and compositor export are separate
capabilities; this example does not claim them. Procedural shader graphs must
be baked separately for game-engine runtime use.

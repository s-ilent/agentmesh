# Tissue — curved component tessellation

Use the pinned Tissue 0.3.76 addon directly, including its original PATCH mode
for mapping a component onto subdivided quad patches. The example builds an
editable curved carrier and one closed aperture motif, maps it over the screen,
then edits the motif and refreshes the same tessellation. No new tessellation
algorithm is implemented in AgentMesh.

```sh
python am.py sources collect acquisition.zip tissue --profile selected --fetch
python am.py setup acquisition.zip workspace --specialist-only --extra-toolkit tissue
python am.py --workspace workspace exec /path/to/blender -b --factory-startup \
    --python-exit-code 1 -P examples/tissue_curved_screen.py -- screen-output
```

Use Blender 4.5.17. In an existing full workspace Tissue is already available
through the construction directory. The loader also supports the exact
selected-source workspace when no construction directory is configured.
For your own carrier select the component and active quad carrier, add a
Subdivision Surface modifier, and use the original
`bpy.ops.object.tissue_tessellate(generator=..., component=..., fill_mode="PATCH", mode="LOCAL", scale_mode="CONSTANT")`.
Local component coordinates X/Y correspond to the 0..1 cell; Z represents
offset along the surface normal. Retain the source objects and call
`bpy.ops.object.tissue_update_tessellate()` with the result active after edits.
Check output topology, material assignment and physical clearances. This
example does not certify arbitrary patch boundaries or intersections.
## Verified result

[Run 52468908100](https://github.com/s-ilent/agentmesh/actions/runs/52468908100)
used Blender 4.5.17 LTS and the exact acquired Tissue 0.3.76 source.
The 40-face carrier produced 40 individually closed ring components,
1,280 vertices and 1,280 quads. Increasing the aperture reduced total
signed mesh volume from 1.143 L to 0.768 L (32.8%) without changing
the carrier's vertex coordinates or the tessellated vertex/face counts.
The two exported GLBs each have 2,560 triangles, one material and explicit
normals. The refined Blender render was reviewed; the actual editable
blend and GLBs are retained as workflow evidence, not source-package files.

The rings intentionally have gaps and are not one connected manufacturable
sheet. The material is a simple procedural satin brass shader; there are
no UVs or baked maps in these GLBs. Clearance, intersection and complete
Tissue operator qualification remain outside the tested scope.
See [qualification receipt](../reports/qualification-tissue-patch.json).


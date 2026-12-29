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


## Non-destructive surface lattice deformation

For reshaping an existing patterned mesh, select it and make a rectangular
quad grid the active object. Run the original `bpy.ops.object.lattice_along_surface(set_parent=False, hide_lattice=False, high_quality_lattice=True)`.
The generated Blender lattice modifier retains the editable donor mesh; the
upstream grid traversal defines its UV orientation. Inspect orientation and
clearances before accepting the result. The lattice is not a live reference
to the target grid. Edit its control points for subsequent changes.

```sh
python am.py --workspace workspace exec /path/to/blender -b screen.blend --python-exit-code 1 -P examples/tissue_surface_lattice.py -- lattice-output
```

The example recovers a planar version of the existing Tissue screen and
uses the upstream lattice operator to reshape it onto a compound-curved
carrier. [Execution run 52479826122](https://github.com/s-ilent/agentmesh/actions/runs/52479826122)
passed on Blender 4.5.17. The original 1,280 vertices, 1,280 quads, material
indices and rest positions were preserved, while the evaluated vertical span
increased from 6.0 mm to 147.25 mm. The editable 9 × 7 × 8 lattice has 504
control points. The evaluated mesh had manifold edges, positive signed
volume and no zero-area faces. The actual exported GLB contains 2,560
triangles and one material; the matched planar and deformed renders were
reviewed. The original run 52477755737 exported the undeformed rest mesh
because glTF modifier evaluation was disabled. The corrected export uses
`export_apply=True`; actual GLB reimport verifies the 147.25 mm vertical
span and 2,560 triangles, while the saved blend remains editable. See [qualification receipt](../reports/qualification-tissue-lattice.json).
This is a topology-preserving deformation of a pre-UV patterned mesh, not
a guarantee of UV stretch, collision freedom, constant thickness or
strain-limited deformation. It is not a replacement for cloth simulation.

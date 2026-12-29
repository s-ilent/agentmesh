# Growth structures: pitcher plant, fountain grass, hydrangea

Run `python examples/authoring/growth_structures/build.py results/growth-structures` from the toolkit root after installing TreeGen Studio and its Three.js dependency.

Three original growth definitions use the native brush tessellator, sweeps, blades and procedural material maps. Stock species keys select only texture styles. No reference meshes, extracted geometry or prebuilt species growth routines are used.

* Pitcher: Sarracenia-inspired clump, continuous hollow pitcher walls with rolled rim, inner floor and raised operculum; longitudinal wings and pigmentation. The tip is nearly closed geometrically, not a validated watertight solid.
* Grass: fountain-shaped clump with tapered folded blades and branching, paired glumes and awns. The seed head geometry is relatively expensive.
* Hydrangea: terminal corymbs with independently oriented four-sepal florets and small centres, broad serrated leaves. The head is a stylised mophead, not a complete botanical simulation of fertile and sterile florets.

Default seeds 91 and 207; the build independently reopens the GLBs and checks triangle counts. High-detail modelling studies, not final game LODs. Diagnostic previews do not evaluate PBR, transmission or wind. See verification.json.

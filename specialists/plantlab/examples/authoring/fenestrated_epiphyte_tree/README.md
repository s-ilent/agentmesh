# Fenestrated foliage, bracted epiphyte, and weeping tree

Run from the toolkit root after installing TreeGen and Three.js:

```
python examples/authoring/fenestrated_epiphyte_tree/build.py results/fenestrated-epiphyte-tree
```

This independently authored program uses the existing native brush's patch,
sweep, stem, and blade functions. The catalogue species selects the texture
atlas, not a stock growth routine. Seeds 91 and 207 were built and viewed
from two angles. All six GLBs were reopened and their face counts checked.

- Monstera: staggered climbing nodes, petioles, aerial roots, irregular
  split margins and genuine geometric fenestrations. Separate surface bands
  retain UV seams; coincident normal vectors are averaged.
- Bromeliad: tank rosette, red terminal bracts, separate cream tubular
  flowers. No stock flower meshes.
- Willow: tapered trunk, primary branches and lateral arms supporting
  long pendent shoots with alternate narrow leaves.

`recipes.json` contains parameters, and `specimens.mjs` contains the growth
program. `verification.json` documents the actual result. These are
high-detail static modelling studies: willow geometry is costly,
Monstera has fairly regular lobes, and the bract shapes could be softer.
CPU previews are not full PBR renders. No generated meshes or textures
are stored in the main toolkit archive.

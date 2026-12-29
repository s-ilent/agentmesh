# New growth forms

Four independently authored growth programs using TreeGen Studio's native brush API. The species keys in `recipes.json` choose a texture-atlas style, not a stock growth routine. References and measurements are valid authoring inputs; this particular experiment needs no reference assets.

- Fern: arching rachises and individually curved, tapering pinnae.
- Moth orchid: basal foliage, aerial roots, arching spikes, three sepals, two broad petals, a three-lobed labellum with golden callus ridges and curved central column.
- Echeveria-inspired succulent: spiral rosette with thick, curved spoon-shaped leaves. UV seams and collapsed tip rings are not a watertight manufacturing mesh.
- Morning glory: stems twine around assumed vertical supports, heart-like leaves, fused basal tubes with five softly scalloped, radially pleated corolla lobes and separate stamens. Support geometry is not included; this is not a collision-aware surface growth program.

From the toolkit root after setting up TreeGen Studio:

```sh
python examples/authoring/new_growth_forms/build.py results/new-forms
```

Optional actual GLB material review in Blender (seed 91):

```sh
blender -b -t 4 --python examples/authoring/new_growth_forms/studio.py -- results/new-forms full
blender -b -t 4 --python examples/authoring/new_growth_forms/studio.py -- results/new-forms detail
```

The close-up cameras are framed for the bundled seed and parameters. The diagnostic review includes both seeds. The plants are modelling studies rather than exact botanical species matches. Triangle counts are high for VR production; no LOD, wind, or complete collision validation was performed. The native recipe rules clamp the succulent height to 0.16 m. See `verification.json` for actual results.

Flower refinement (v0.15.1): orchid petals and sepals have distinct outlines, and morning glory has a flared five-lobed limb. The extra tessellation is intentional for close-up review; no production LOD pass.

Orchid growth-habit revision (v0.15.4): two unequal arching racemes, flowers distributed by arc length with short curved alternating pedicels, broader rounded petals, distal buds, distichous leaves with age-dependent posture, and curved aerial roots. Each flower uses the local raceme tangent and a variable angle to the open side of the arch; projected gravity sets the lip direction. `facingAzimuth` controls the plant's exposure direction (default derived from the seed). Both seeds were reviewed from eight azimuths in the diagnostic renderer and their GLBs reopened. Blender and full regression tests were not rerun. This is a high-detail study, not an optimised asset.

Botanical reference: American Orchid Society, [Phalaenopsis, The Genus](https://www.aos.org/phalaenopsis-the-genus) and Australian National Botanic Gardens, [Phalaenopsis](https://www.anbg.gov.au/cpbr/cd-keys/RFKOrchids/key/rfkorchids/Media/Html/genera/Phalaenopsis.htm).

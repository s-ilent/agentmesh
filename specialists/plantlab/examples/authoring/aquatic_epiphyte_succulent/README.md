# Aquatic, epiphytic and succulent growth forms

Run from the toolkit root with TreeGen Studio installed:

```sh
python examples/authoring/aquatic_epiphyte_succulent/build.py results/aquatic-epiphyte-succulent
```

Three authored growth programs, two seeds each. `specimens.mjs` calls the native
brush geometry and texture APIs; species keys are material donors only. The
water lily includes an open basal sinus, submerged petioles, separate petal
whorls and stamens. Staghorn fronds use recursively split ribbons and basal
shield fronds. Aloe leaves have closed fleshy cross sections, serrated margins,
and individual tubular flowers with upper buds.

No reference model geometry is used. Adjust species-specific parameters in
`recipes.json`. The water lily needs a water surface at its pad height and the
staghorn needs a vertical host; neither is part of the export. Diagnostic
renders are not full PBR. Staghorn junctions and aloe geometry cost need further
refinement. See `verification.json` for the actual build results.

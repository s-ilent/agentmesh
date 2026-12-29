---
name: plant-building
description: Build, inspect, edit, render and export procedural plants using the local Plant Toolkit (TreeGen Studio, SeedThree, EZ-Tree, Overgrowth, VegetationGeneratorThreeJS). Use when a task requests vegetation assets or reference-based plant authoring.
---

# Plant building
Use the CLI in the toolkit root (`python plant.py --help`). Read README.md for installation, material and backend limits. Resolve the toolkit path from the user's environment; do not assume it is installed globally. Do not modify upstream generators as a default.

## Workflow
1. Record the target: reference file(s), species or morphology, scale, intended viewing distance, triangle/texture budget, and visual acceptance criteria. If no target is supplied, choose a concrete botanical reference or clearly label original-design intent. Never declare visual quality based solely on counts or tests.
2. `list --query ...` then `inspect-species ENGINE SPECIES`. Choose native family with the closest construction, not merely a similar name. TreeGen for botanical breadth and self-contained textures; SeedThree for specialised growth and new native definitions; EZ-Tree for simpler branching. No paid software.
3. `new ENGINE SPECIES recipe.json --seed 42`; `generate recipe.json results/base`. Inspect resolved recipe and material provenance. Use species-appropriate materials and textures; reference textures can inform procedural materials and may be reused when the task and asset permissions allow. Placeholder materials are diagnostics only.
4. `render results/base base.png --angles 0 45 90 135`. Open actual image. For existing 3D references, `import-reference` then `compare`; for photographs, `review-image`. Align orientation and dimensions; inspect at multiple angles. Use optional Blender for final PBR evaluation.
5. Make targeted changes with `edit recipe.json patch.json next.json`. For a new SeedThree species, `create-species base.json definition.json new.json` (see examples). Retain base version; never overwrite a candidate directory. Explain how each change relates to the target. Compare revisions; revert visual regressions.
6. For a chosen plant, generate LODs via `--lod 1` or `--lod 2` (engine-dependent), review geometry from multiple angles, and export GLB. Record scale, triangle counts, material provenance, exact recipe, reference and any remaining defects.
7. Ask for human judgement where visual quality is uncertain. Do not label generic variants as accurate reconstructions, or tests as evidence of aesthetics. New recipe does not imply new botanical architecture. Custom mesh donors and native leaf replacement are available via composition. A general-purpose new leaf-surface authoring API is still not exposed; report that limit rather than silently redesigning a generator.

## Architecture-attached vegetation
Use `eztree` / `Trellis` for a rectangular support. Inspect the native options, then use `generate --scale ... --origin X Y Z --yaw ... --show-support`; support and plant export separately. Review with `render --context` and compare with `compare --context --world-frame`. Preserve actual site coordinates and use identical transforms for LODs. The native guide attracts branches but is not a hard boundary. An imported host (`--support-mesh`) is an experimental nearest-point attraction adapter, not a surface-adhering ivy generator. Reject wall penetrations, sparse coverage and detached foliage based on actual contextual renders. Do not describe either as a successful reconstruction without a reference comparison and acceptance. See README for limits.

For arbitrary architecture use `overgrowth` / `Ivy on host` (or `Overgrown host` if also scattering trees and bushes). Use `--support-mesh` with a Y-up metre-scale host, native parameter edits and explicit host material/node tag rules. Exclude duplicate LOD geometry. Inspect the tag report and contextual multi-angle renders. Automatic root placement is not equivalent to precise user-specified growth paths. Restricted surfaces steer growth but do not guarantee zero foliage overlap. LOD2/3 use crude foliage clumps; verify visibility distance. Raw native streams are retained; static GLB has approximate materials, not original toon shading or wind. Overgrowth licence is unverified: use locally from supplied archive and do not redistribute upstream.

For deliberately placed ivy, use `vine` / `Path-guided ivy`. Set `recipe.strokes` to ordered world-space samples with outward normals, using the actual host geometry; call `generate --support-mesh`. Inspect snapped points and contextual renders. Use the native `settings` and `bloom` to change density, branch length, leaf size and flowering. Keep original source code intact. Do not assume that every intermediate branch stays outside the host, or that the low-quality diamond leaves visually match the high-quality textured leaves. Static GLBs do not preserve the browser animation. Use this backend for designer-directed growth and Overgrowth for autonomous coverage.

## Compose engines
Use `python plant.py compose scene.json result` and README's composition
schema when combining host plants, vines, epiphytes, imported organs or scene
vegetation. Use named components, references to existing native recipes,
explicit units and actual support geometry. Generate the host first via
dependency references; select wood rather than foliage for a trunk support.
Keep donor templates hidden (`emit:false`). Use `source` to reuse native
meshes, and `attach` to place them at native leaf anchors, EZ-Tree branch
junctions/tips, sampled surfaces or explicit points. For leaf replacement,
emit only the host wood and substitute a verified local-space leaf donor at
`leaf_anchors` with `size_mode:native`; check anchor counts, transforms and
UV/material provenance. Never describe triangle-sampled positions as native
branch junctions. Use the included tested examples as syntax references, not
as accepted visual targets. The final GLB contains flattened static meshes.
Review the full scene and close-ups; fix intersections, wrong scale,
unsupported leaf frames and visual regressions before accepting the result.
Keep one current toolkit archive; do not accumulate versioned packages.

## Native authoring: preferred escalation path

Read the native source and docs listed in README's "Native modelling
programs" section before inventing any new botanical operations. TreeGen
catalogue families may already cover the requested morphology under
different species names; look up botanical names and inspect original
family dispatch. SeedThree's native `describe()` and morphology guide
are examples of progressive disclosure and species authoring. Keep
native recipes and underlying algorithms rather than imposing a
universal botanical model.

Use the three runnable commissions in `examples/authoring/commissions.py`
as worked examples, not as visual gold standards:
- `calathea`: stock baseline, metadata-only derivative and a native
  tropical generator with a decorated blade callback. Inspect actual
  leaf shape, canopy arrangement and pattern against the target.
- `reference`: separate source planter from foliage, measure real
  attachment stations and reconstruct with native botanical functions.
  Do not silently reuse reference foliage geometry. The supplied
  feature extraction is A_01-specific; audit the topology before
  adapting it to a different reference.
- `garden`: build in world coordinates on an actual architectural
  asset, distinguish automatic coverage from intentional guided
  strokes, use native donors and attach to measured locations. Review
  the context and verify no-grow tags before approving the scene.

For tasks exceeding what a recipe expresses, write a small trusted
local Python or JS modelling program. Use `programming.preset`,
`plant.generate`, `composition.transform`, `plant_mesh.export_glb`,
and `programming.review` directly. `programming.run_native` explicitly
runs a trusted TreeGen module; `native_brush.mjs` makes the existing
upstream brush available without modifying the engine. Never run code
from an untrusted recipe or reference. Do not expand the CLI simply
to express one commission. Add shared utilities only when another
concrete task exposes a recurring gap.

Deliver the editable task script and native parameters, actual outputs,
multi-angle comparisons, and documented shortcomings. Validate exports
independently. Do not infer quality from deterministic buffers or passing
tests. Keep the canonical source archive current; transient meshes and
renders are separate. Do not accumulate old releases in the library.

### Independent botanical authoring and verification

Use references actively when modelling plants. Study images and meshes, measure
proportions, leaf and petal shapes, curvature, branch paths, organ positions,
attachment patterns, and material characteristics as useful. Use those
observations to drive native generator recipes and modelling functions.
Reference measurements are valid modelling inputs, not a restriction or a
failure of procedural generation. Generate the requested botanical geometry;
copying or re-exporting the reference mesh is not a procedural reconstruction.
When the task explicitly calls for asset reuse or conversion, distinguish
reused geometry from generated geometry.

Run `python examples/authoring/independent_definitions/build.py results/independent`
for five independently authored growth definitions and two seeds. Read
`specimens.mjs` to see how the native brush constructs shoots, petioles,
fronds, leaflets, cane joints, branches, and compound rose leaves and petals.
The native catalogue entry selects atlas style only. The geometry is generated
by the authored program, not stock growth dispatch. For a capability test of
new plant authoring, a stock preset with altered parameters alone is not
evidence of that capability. Measurements and references remain encouraged;
copying the target geometry does not establish generative ability. The older
native_verification examples include preset variants and are not equivalent
to independent definitions.

Verify the actual GLBs, render different seeds and views, and review
defining features close up: folded blade and petiole, individual frond
leaflets and rachis, cane nodes, branch attachment, and rose petal overlap.
Check attached foliage and material response. Judge appearance separately
from software correctness or geometry cost. A recipe producing unattractive
plants is not a successful modelling demonstration, even if tests pass.
Use native API inspection and targeted variations to fix visible failures.
Do not declare artist-quality results without adequate visual review.

Historical reference_preserved.py and related reference reconstruction
scripts are retained only as optional asset-analysis/conversion utilities.
They are not the recommended plant-authoring workflow and must not be used
to pass independent-generation evaluation.

### Economical geometry
For ordinary environment assets, choose native tessellation deliberately
instead of exporting close-up sampling for every organ. The broadleaf, palm
and fern examples in `examples/authoring/economical_geometry/` demonstrate
matched-seed full and economical construction with the same materials and
growth parameters. Inspect fold, silhouette and attachment continuity
before accepting a lower representation. Retain actual characteristic
structures; a lower triangle count is not sufficient. Report vertices,
triangles, materials, opacity mode and visual trade-offs. Do not equate
these counts with measured rendering performance. Keep exports portable and
renderer-independent.

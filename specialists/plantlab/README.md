# Plant Toolkit v0.19 — economical native geometry
Offline, agent-oriented CLI for five unmodified procedural vegetation engines. This is an authoring and diagnostic tool, not a plant quality benchmark. No paid tools or external API keys.

## Reference-driven modelling

Use reference images, meshes and measurements to inform generated geometry,
including per-organ paths, profiles, attachment positions and material
characteristics. The objective is to generate botanical geometry, not to
copy the reference mesh. The no-reference-input example below is a specific
standalone generation test, not a restriction on other modelling tasks.

## Independent generation study

```sh
python examples/authoring/native_verification/build.py results/independent
```

Five plant types at two seeds, generated using the original TreeGen Studio
archive and procedural materials only. No original reference mesh, texture,
UV, measured organ positions or reference-file input is used. The rose and
broadleaf examples use task-specific programs over native growth and surface
APIs; palm, bamboo and tree use edited native recipes. The rose callback
preserves layered overlapping petals, not spherical flower substitutes.
The compact rose uses five longitudinal and eight transverse intervals per
petal. Full detail is available by setting the rose parameters `compact`
to `false` in `recipes.json`.

This study was independently rerun against a fresh source extraction:
10 GLBs reopened and triangle counts matched, each seed differs, and 931
upstream files remained byte-identical. The result is a visual authoring
study, not an artist-quality certification. The diagnostic renderer is not
PBR, and the current geometric roses and palms remain expensive.

## Historical asset-preservation utilities (not procedural authoring)

These utilities re-export original authored geometry. They are not procedural modelling, do not constitute independent reproduction, and are not recommended for authoring new vegetation. Only use them for an explicit asset-preservation or conversion request.

```
python examples/authoring/reference_preserved.py A results/a --archives /path/to/archives --blender /path/to/blender
python examples/authoring/reference_preserved.py B results/b --glb original_B.glb
python examples/authoring/reference_preserved.py C results/c --glb original_C.glb
```

The new path partitions source geometry into named editable organ groups,
validates all expected feature counts, and produces a GLB with the original
indexed surfaces, binary attributes, original node placement and materials.
At neutral settings it retains the **entire original imported mesh**; this
is preservation rather than procedural remeshing. It requires the original
FBX archive or its Blender-exported GLB. A retains its 13 folded blades and
petioles; B retains 9 fronds, 9 stems and 9 caps (45 triangles); C retains
96 leaves, 3 jointed canes, 26 small stems and 29 termination-detail groups
(184 triangles). Triangle counts are 768, 1291 and 2208 respectively.
Both source UV and color streams are preserved, unlike the diagnostic import
path. Source material settings are retained, not converted to custom VR shaders.

`recipe.json` identifies the exact source by SHA-256 and records organ
membership without storing source geometry or texture data. Individual
A_01 leaf/petiole yaw edits can be made by adding e.g.
`{"organ":"leaf_and_petiole_001","yaw_degrees":12}` to `edits`, then rerunning
with `--recipe recipe.json --glb original_A.glb`. The complete organ is
transformed rigidly around its measured base; its folded geometry is not
resampled. Individual B/C edits are deliberately rejected until connected
stem/cap attachment hierarchies are implemented. Original placement is
retained, including A's scene offset.

Regression tests (requires source GLBs named A.glb, B.glb, C.glb):
```
PLANT_PRESERVED_REFERENCE=/path/to/references python -m unittest -v test_reference_preserved
```
The five targeted tests pass; all three neutral GLBs reopen and retain
byte-identical source binary chunks and material definitions. This compares
the Blender-exported GLBs, not the original game shader or all FBX metadata.
The full engine suite was not rerun. No engine changes were made.

## Setup
Requires Node.js 22 (tested 22.16), Python 3.10+ with NumPy, Pillow, Numba and trimesh. Install the Python requirements in a virtual environment if needed. For fully offline machines those Python wheels must already be available.

Place the following original archives in one folder (they are NOT bundled):
- ProcThreeTree-main.zip, SeedThree-main.zip, ez-tree-main.zip
- three-0.187.0.tgz, three-0.184.0.tgz, three-0.167.1.tgz, lil-gui-0.21.0.tgz

Run `python setup.py /path/to/archives`. It creates `engines/`, including its provenance manifest. It refuses to replace existing engines. This setup supports the supplied archive layouts, not arbitrary future upstream versions. Set `PLANT_ENGINES` to an equivalent preinstalled engine root if desired. No generator source is edited. The EZ-Tree Node loader handles extensionless and JSON imports externally.

Run the integration suite from this directory after installing the required engines (see the final section).

## Quick start
```
python plant.py list --query palm
python plant.py inspect-species treegen "Golden Cane Palm"
python plant.py new treegen "Golden Cane Palm" palm.json --seed 42
python plant.py generate palm.json results/palm
python plant.py render results/palm palm_views.png --angles 0 45 90 135
python plant.py generate palm.json results/palm_lod1 --lod 1
python plant.py compare results/palm results/palm_lod1 --output palm_lods.png
python plant.py inspect results/palm
python plant.py export results/palm palm.glb
```
`generate` writes a native resolved recipe, inspection, indexed raw buffers, texture buffers, and static GLB. It refuses to overwrite a result directory. `new`, `edit`, `create-species`, `render`, `export`, and review commands can overwrite their explicitly named output files. Successful CLI calls return JSON. `render` and `compare` produce files, which an agent should open and inspect, not just read their path.

## Native recipes
The envelope is `{"format":"plant-toolkit/1","engine":"treegen|seedthree|eztree|overgrowth","name":"label","recipe":{...}}`.
Keep engine-native fields. `inspect-species` gives the native schema/defaults. `edit input.json patch.json output.json` deep-merges JSON objects into the native recipe; arrays replace rather than merge. The engine resolves/clamps its own values; inspect the generated effective recipe. TreeGen options are recipe fields, SeedThree controls under `controls` (top-level `seed` controls the generation seed), EZ-Tree options under `options` (including `options.seed`). No claim that all fields are meaningful across species.

`create-species` makes a named recipe, or a new native SeedThree species key:
```
python plant.py create-species examples/seedthree.json examples/new_species_definition.json new.json
python plant.py generate new.json results/ornamental --leaf leaf.png --bark bark.png
```
The definition includes `key` and `overrides` merged into the stock species definition at runtime. The new key is registered each invocation, so the complete definition travels with the recipe. TreeGen/EZ-Tree named recipes reuse existing native plant families; this does not implement new botanical algorithms. The example ornamental is a functional test, not an aesthetically validated plant or reference match.

## Materials
TreeGen uses native CPU-generated albedo/normal/ORM maps. SeedThree and EZ-Tree use geometry-only defaults unless supplied `--leaf` and `--bark` PNGs; those are static diagnostic replacements, not native shader graphs. `inspection.json` records per-part material sources. UV/texture orientation is retained in raw diagnostic format. Overrides apply by part category; they do not replace individual leaf geometry and may be unsuitable for atlased compound foliage. Native materials, wind, GPU impostors, specialized fruit/spine shading and full PBR appearance are not reproduced. Instancing is expanded into geometry in the static GLB. Missing original textures remain missing; no download or silent synthesis.

## Reference review
```
python plant.py analyse-reference target.png
python plant.py analyse-reference target.glb
python plant.py import-reference target.glb results/reference
python plant.py compare results/reference results/palm --output comparison.png
python plant.py review-image target.png results/palm review.png
```
For supported meshes (GLB/OBJ/PLY), import applies scene transforms and retains readable albedo/UVs; use `--up z` for Z-up assets. For FBX, first convert with an installed Blender:
`blender -b -P blender_reference.py -- target.fbx target.glb`
This optional Blender script was not tested here (Blender executable absent). Reference comparisons share orthographic scale and individually center plants by bounds. Camera orientation, ground, texture interpretation and reference scale must be checked manually. Image review shows original and candidate framing, not a pixel-aligned metric. The preview is simple CPU albedo/vertex-colour shading, alpha cutout and depth testing, NOT PBR. Do not use it for final material acceptance.

## Agent skill
See `skills/plant-building/SKILL.md`; give it to any coding agent with filesystem and shell access. It documents choosing a backend, reference-driven iteration, recording actual target and reviewing before acceptance. No MCP service yet. CLI works without a hosted model or service. No new geometry engine, custom leaf modelling, general foliage mesh replacement, or autonomous inverse fitting is implemented in this release.

## Climbing plants and scene placement (v0.2)

Native EZ-Tree trellis support uses the upstream `Trellis` preset and its existing attraction algorithm. The local X/Y grid is vertical and its Z coordinate controls separation from the plant root. Native options are in `recipe.options.trellis`; `inspect-species eztree Trellis` reveals the parameters. Dimensions and force distances use **native units**, not metres. `--scale` converts all output geometry uniformly into scene units. `--origin X Y Z` and `--yaw DEGREES` apply a Y-up world transform after generation. For example:
```
python plant.py new eztree Trellis trellis.json --seed 41563
python plant.py edit trellis.json examples/trellis_patch.json trellis_wide.json
python plant.py generate trellis_wide.json results/trellis --scale 0.1 --origin 0 0 0 --yaw 0 --show-support --leaf leaf.png --bark bark.png
python plant.py render results/trellis trellis_views.png --context --angles 0 45 90
python plant.py generate trellis_wide.json results/trellis_lod1 --scale 0.1 --show-support --lod 1 --leaf leaf.png --bark bark.png
python plant.py compare results/trellis results/trellis_lod1 --context --world-frame --output lods.png
```
`--show-support` explicitly requests the native grid even when the recipe's editor visibility is false. It emits `support.glb` and `context/` separately; `plant.glb` remains vegetation-only. The grid uses diagnostic solid colour. A 500-bar safety cap applies. `--context` includes the support in review renders; `--world-frame` keeps all candidates positioned in the same coordinate frame instead of individually centering them. Placement is recorded in `placement.json` and `inspection.json` and must be supplied again when generating an LOD.

### Experimental mesh attraction (not true ivy)
```
python plant.py generate trellis_wide.json results/wall --scale 0.1 --support-mesh host.glb --leaf leaf.png --bark bark.png
python plant.py render results/wall wall_views.png --context --angles 0 45 90
```
EZ-Tree only; requires enabled native trellis force. The host is a Y-up triangulated GLB/OBJ/PLY in world coordinates with 1–10000 triangles. The adapter converts the host into plant-local coordinates and overrides the existing nearest-grid-point query on the runtime tree instance to return the nearest point on a host triangle. No source files in the three engines are modified. It reuses native force, branching and meshing, not a new growth simulation. The search is brute-force, so simplify dense host meshes. Support geometry is exported separately for review, not modified. Keep original host file and exact generation arguments for reproducibility; `guide_triangles.bin` and `placement.json` record the resolved input. There is **no** collision, surface-side constraint, tip adhesion, wall coverage objective, obstacle tagging, or guaranteed wrapping around corners. Do not treat this mode as ivy. Branches and leaves may penetrate the host or grow beyond edges. The `inspection.json` records distance of branch skeleton stations to the guide in output units (median, p90, mean); this is a diagnostic, not an aesthetic or collision score.

## Overgrowth (optional fourth backend)
Requires the user-supplied `plants-main.zip` and a C++17 compiler (tested with g++ on Linux). Run `python overgrowth.py install /path/to/plants-main.zip` after the normal offline setup. Set `OVERGROWTH_LIB` to an already compiled shared library if appropriate. Windows setup is not tested or implemented; macOS build command is provided but not tested. No upstream Overgrowth source, binary or host model is bundled. The supplied archive contains no LICENSE file; clarify permissions before redistribution or publishing derived software/assets.

```
python plant.py list --engine overgrowth
python plant.py inspect-species overgrowth "Ivy on host"
python plant.py new overgrowth "Ivy on host" ivy.json --seed 42
python plant.py edit ivy.json examples/overgrowth_wall_patch.json wall_ivy.json
python plant.py generate wall_ivy.json wall_result --support-mesh wall.glb
python plant.py render wall_result wall_views.png --context --angles 0 45 90
python plant.py generate wall_ivy.json wall_lod1 --support-mesh wall.glb --lod 1
python plant.py compare wall_result wall_lod1 --context --world-frame --output review.png
```
Host geometry must be Y-up in metres and triangulated (GLB/OBJ/PLY). Host node transforms are applied before the native BVH is built. For host mode do not specify output placement/scale: transform the host itself. `host.include` is a regex over node, geometry and material names; select **one** LOD if the host file includes several. `host.tag_rules` is an ordered list of `{ "pattern": "...", "tag": "solid|ground|noGrow" }`. First match wins, unmatched faces are solid. Defaults recognise `window|glass|door` and `ground|terrain`; inspect the actual mesh names and change the rules as needed. `host.ground_margin` > 0 adds a rectangular ground patch at the selected host's minimum Y; use only if appropriate. Tag report and selected host export are retained for inspection. Tags apply to all faces in each selected primitive/node, not arbitrary face subsets of one primitive. Partition host mesh if necessary. `Ivy on host` disables bushes and trees; `Overgrown host` enables native scatter. Root seeds are chosen by the upstream generator; explicit root positions and painted paths are not exposed by its C API. `Round bush`, `Tall bush`, `Spreading bush`, `Flowering bush`, `Round tree`, `Oak`, `Grass tuft` are standalone modes. `recipe.params` exposes the 53 native parameters (schema contains bounds); `recipe.size` controls bush/tree size, `recipe.crowding` tree crowding. `--lod 0..3` exports one native LOD, deterministic with identical seed/host/parameters. Some species may produce empty distant LODs; empty meshes are rejected explicitly.

`native_streams.npz` preserves native positions, packed normals/leaf U, shade/leaf V, aux/wind/birth/material and triangle indices in native coordinates. The static GLB uses per-material vertex colors, an alpha texture derived from the native analytic leaf outline, and approximated shade. It does **not** reproduce native toon shading, hue variation, wind, growth animation or cross-fades. The plant GLB and selected host `support.glb` are separate. No guarantee of perfect collision or leaf clearance. LOD2/3 deliberately use clump volumes; inspect them rather than assuming visual equivalence.

Validation: 13/13 toolkit integration tests passed on clean archives and a Linux native Overgrowth build. Upstream native tests reported one failure (three tree foliage vertices inside a closed host across six seeds; assertion `inside == 0`). Do not claim collision-free growth. See `upstream_overgrowth_tests.log`. No original engine source files were changed.

## VegetationGeneratorThreeJS (fifth backend: `vine`)
MIT upstream. Headless adapter uses the original IvyPlant class, seed, growth, native branch geometry and leaf texture operations. No original generator code modified. Requires Node.js 22.16+ with `--experimental-transform-types`, the supplied `VegetationGeneratorThreeJS-main.zip` and `three-0.187.0.tgz`, and Python CairoSVG (requires system Cairo). Install into the same engine root:
```
python vine.py install /path/to/archives
python plant.py inspect-species vine "Path-guided ivy"
python plant.py new vine "Path-guided ivy" ivy.json
python plant.py edit ivy.json examples/vine_stroke_patch.json placed.json
python plant.py generate placed.json result --support-mesh host.glb
python plant.py render result review.png --context --angles 0 45 90
python plant.py generate placed.json result_low --support-mesh host.glb --lod 1
```
`examples/vine_stroke_patch.json` is specific to the demonstration host, included separately in the examples package. Adapt its coordinates to the target. `recipe.strokes` is a list of paths; each path has at least two points with `position:[x,y,z]` and outward `normal:[nx,ny,nz]`, Y-up metres in host world coordinates. Normals control ray projection. Samples are snapped using the chosen snapDistance (default 0.12 m); off-host samples rejected. The upstream spline interpolates between these samples and reprojects when possible. Provide enough points on the intended surface, especially at corners. Missing intermediate ray hits can cause free growth; this is not a hard collision or window exclusion system. The adapter uses native settings; its documented bounds are toolkit input limits rather than upstream UI limits. `bloom` selects none, buds or open. `--lod 0` uses upstream high quality (curved alpha-masked leaves); `--lod 1` uses upstream low quality (four-triangle opaque diamond leaves). These are quality modes, not a visually matched simplifier. Static exports flatten instances; no animation or wind. Original Canvas2D drawing commands are replayed as SVG rasterized with Cairo, not a pixel-identical browser canvas. Three.js standard raycasts substitute for the missing `three-mesh-bvh`; larger host meshes may be slow. The native tree painter, interactive brush, wind and GUI are not integrated. Support remains separate in `support.glb`.

Validation: 17/17 toolkit integration tests passed (including four new vine tests). All 25 original archive files remained byte-identical.

## Composition (v0.5)
`python plant.py compose scene.json results/scene` executes a dependency graph in
topological order. The result uses the ordinary `inspect`, `render`, `compare`
and `export` commands. Each component retains its effective recipe and native
output; the final `plant.glb` contains emitted meshes with component-prefixed
names. `composition.json` is the input recipe. Paths in that recipe resolve
relative to its original location; keep the original alongside its inputs.
Output directories are never overwritten. To edit a scene, update the recipe
and regenerate into a fresh working directory; this version recomputes the
whole graph rather than caching unaffected nodes.

### Format: `plant-composition/1`
```
{
  "format": "plant-composition/1",
  "components": {
    "host": {"preset":{"engine":"eztree","species":"Oak Medium","seed":42},"scale":0.075,"lod":1},
    "ivy": {"preset":{"engine":"overgrowth","species":"Ivy on host","seed":15},
            "support":{"component":"host","kinds":["wood"]},"lod":1},
    "orchids": {"preset":{"engine":"treegen","species":"White Moth Orchid","seed":18},
                "attach":{"component":"host","mode":"branch_junctions","count":3,
                          "min_y":1.35,"max_y":2.4,"scale":0.75},"lod":1}
  }
}
```
This is a syntax illustration. For the tested recipes use `examples/compose_*.json`.
Each component declares exactly one of:
- `preset`: engine, species, seed and optional native `overrides` (deep merge).
- `recipe`: relative path to a native plant-toolkit/1 JSON, or inline envelope.
- `mesh`: relative path to GLB/OBJ/PLY; optional `up` and semantic `kind`.
- `source`: prior component and optional `kinds` selection; reuse its generated
  mesh and maps without generating again. The source must be authored in its
  local coordinates with intended attachment pivot at the origin.

Common fields: `origin`, `yaw` (degrees), positive uniform `scale`, `include`
(list of emitted part kinds), `emit` (false for hidden donors), `lod`, `leaf`,
`bark`, `materials` (kind to external albedo PNG, retaining existing UVs;
replaces previous maps), `export_component`. An EZ-Tree native trellis can be
included with `show_support: true, emit_support: true`. External supports are
emitted as separate components to avoid double geometry.

`support`: either a mesh path or `{component,kinds}`. A host is generated and
transformed first; selected parts are exported as a world-space host for the
dependent Overgrowth, Vine or EZ-Tree growth adapter. For Vine the recipe's
explicit strokes must already be in that world frame. No guarantee of collision
avoidance or window clearance. Engine part-kind classification is adapter-based
and must be checked before selecting wood. Imported assets default to kind
`reference` unless explicitly relabelled.

`attach`: `{component,mode,...}` supports:
- `leaf_anchors`: actual recorded leaf positions, XYZW quaternions and sizes
  from EZ-Tree, and TreeGen's native leaf-frame API on supported species/LODs.
  For TreeGen frames with distinct width and length, native sizing preserves
  both. No such frames are invented for other backends.
- `branch_junctions`, `branch_tips`: native EZ-Tree branch start/end transforms.
  These are branch-centreline points, not collision-resolved exterior sockets.
- `surface`: area-weighted triangle sampling, `count`, `seed`, optional `kinds`,
  `min_y`, `max_y`, `min_normal_y`. Not a botanical skeleton or collision test.
- `explicit`: `points` array of `{position,normal?,quaternion?,size?}`.

Attachment options: `count`, `stride`, `seed`, `min_y`, `max_y`, optional
native frame `kind`, `align` (`native`, `normal` or `upright`), `scale`,
`offset` (along local +Y), and `size_mode` (`fixed` or `native` for leaves).
For attached components use attachment scale, not component scale. Imported
organs should have base at origin and tip along +Y. UVs and source maps are
preserved during instancing; positions/normals are correctly transformed.
Native anchor counts and the selected transforms are recorded. Attachment
instances are flattened in GLB, not GPU instanced. Maximum 2048 attachments
per component, 2 million triangles per transformed component, 4 million
triangles in emitted scene. Set `stride` or native LOD to manage large plants.

### Botanical composition / organ extraction
A `source` can select one indexed connected mesh island with `island` and
a native `anchor` index. The source must expose actual leaf frames and the
selection must resolve to one mesh part. A bounds check rejects obvious
island/frame mismatches. This does not infer arbitrary organ topology:
verify the chosen island against the native frame and close-up render.
Some compound organs have multiple islands; import a prepared local organ
mesh or use a whole plant/frond donor when appropriate.
`examples/compose_botanical.json` extracts an actual two-triangle textured
TreeGen English Oak leaf (LOD1), then substitutes it at all 576 native EZ-Tree
leaf placements, leaving the host's wood mesh unchanged. Original TreeGen UVs,
albedo, normal and ORM maps remain intact.

### Run the examples
```
python plant.py compose examples/compose_botanical.json results/botanical
python plant.py compose examples/compose_tree_host.json results/tree_host
python examples/make_composition_host.py
python plant.py compose examples/compose_architecture.json results/architecture
python plant.py render results/architecture architecture.png --angles 0 45 90
python -m unittest -v test_toolkit test_support test_overgrowth test_vine test_composition
```
The supplied examples use original generator recipes, not changes to upstream
geometry. The archived recipes omit diagnostic user-provided leaf and bark
textures; add `leaf`/`bark` paths to the relevant nodes for a textured preview.
The demonstrated scene renders use those recovered diagnostic textures. The
toolkit does not bundle upstream assets, generated GLBs or prior archives.

The original v0.5 release passed 22 integration tests. See the v0.6 validation log for the current results. Tested on the supplied clean engines with Node
22.16 and native Overgrowth. No engine code modified. Static composition does
not synchronize wind, animation or cross-engine LODs; specify each component's
LOD explicitly. Imported PBR materials are only partially preserved by the
current importer; generated donors retain native maps. Visual quality,
attachment clearance and reconstruction fidelity still require manual review.

## Native modelling programs (v0.6)

The CLI and composition recipes are conveniences, not a mandatory modelling
language. Use `programming.py` for ordinary Python tasks: `preset`, `run_native`
and `review`, together with `plant.generate`, `plant_mesh.load/export_glb`
and `composition.transform/compose`. Write a small task-specific script
that calls the original APIs where necessary. Do not add an abstraction
merely because a new plant needs a few different controls.

`run_native(path, spec, output, parameters)` explicitly executes a trusted
local JavaScript module with an exported `build({T,api,imp,recipe,parameters})`
function. Return `{mesh,kind?,stats?}`. The adapter invokes the module using
the installed TreeGen version of Three.js, then reuses the toolkit's mesh
exporter. This is intentionally explicit executable code, not a script
embedded in a JSON recipe. Never run untrusted programs. Other backends
still use their existing native bridges. The native-program adapter
supports LOD0 only; author a second program or use native supported
generation routes to create and review alternate levels. It exports
static geometry, not native shader/animation state.

`native_brush.mjs` calls TreeGen's original `makeBrush` and `generateMaps`
with a small generic vertex/index sink. It exposes the existing `blade`,
`sweep`, `stem`, `bloom`, `patch`, and other brush operations to task
programs. It does not implement botanical surfaces. The original nature
catalogue entries can additionally be customised through
`recipe.natureOverrides`: `count` (integer 1–100) and `width` (.005–.6)
for the supported tropical, climber, succulent and epiphyte families.
Meaning is **native-family-specific**, not a uniform metre-based
parameter. Such overrides are scoped to the generation process,
preserved in the effective recipe, and never written to the engine.
The base species key remains the original key. These are derived
specimens, not new globally registered stock species.

### Learn the original engines before extending adapters
Paths below are relative to each upstream source archive:
- TreeGen Studio: `src/index.js` exports `rules`, `grow`, `generateMaps`,
  `getLeafTransforms`, `createLeafInstances`, `branchSketch`,
  `createForest`, `createTreeRig`, `epiphyteSettings`, `studyReference`,
  `compareStudy`. `docs/guides/custom-leaves.md` documents attachment IDs,
  orientation, native size and mesh LOD behaviour. `docs/guides/draw-branches.md`
  and `docs/guides/foliage.md` cover authoring tools. `src/nature/catalog.js`
  maps species to families/forms; `src/nature/geometry.js` dispatches them;
  `src/nature/brush.js` and `src/nature/canopy.js` expose actual surfaces and
  tropical/climbing growth. `src/nature/understory.js` contains specialised
  patterned foliage. Most such functions are source-level APIs, not
  exposed by the common CLI; inspect their actual inputs before calling.
- SeedThree: `src/api/README.md`, `docs/morphology.md`,
  `docs/generation-design.md`, `docs/frond-builder.md` and
  `docs/foliage-materials.md`. Use `describe()` for progressive disclosure
  of controls, `getSchema()` and species definitions in `src/species`.
  Headless generation uses placeholders; original PBR texture assets
  are absent in the supplied archive. Do not mistake placeholder maps
  or geometric counts for visual fidelity.
- EZ-Tree: `src/lib/tree.js`, `src/lib/options.js`, `src/lib/presets/`.
  Reuse native skeleton data, trellis and leaf placement. The original
  texture files in this snapshot are LFS pointers.
- Overgrowth: `core/include/plants/api.h`, `core/src/climber.cpp`,
  `core/src/mesher.cpp`, and `core/src/params.cpp`; native host tags,
  growth and LODs. The supplied source licence is unresolved.
- VegetationGeneratorThreeJS: `src/ivy.ts`, original settings, texture
  construction and support projection. Use the existing stroke adapter
  for world-space guided growth.

### Three actual modelling commissions
Run from the toolkit directory after setup. Output directories must be new:
```
python examples/authoring/commissions.py calathea results/calathea
python examples/authoring/commissions.py reference results/reference --archives /path/to/archives --blender /path/to/blender
python examples/authoring/commissions.py garden results/garden
python examples/authoring/commissions.py garden results/garden_far --distant
```
1. Calathea / Goeppertia orbifolia study: inherit Prayer Plant, broaden
   blades, reduce creasing by decorating the native tropical generator's
   calls to `blade`; native procedural materials. Target morphology:
   clumping, rounded green leaves with pale silvery-green stripes.
   References: https://www.rhs.org.uk/plants/357191/goeppertia-orbifolia/details
   and https://plants.ces.ncsu.edu/plants/goeppertia-orbifolia/.
   The derivative is a study, not a validated taxonomic match.
2. A_01 reference: extract original FBX from `plants.zip`, convert using
   Blender, then measure the 13 petiole/blade paths from the original
   atlas-oriented mesh. `reference_features.py` is specific to this
   original topology and atlas, not a generic reconstruction algorithm.
   `reconstruct_a01.mjs` calls the native sweep and blade functions.
   Preserve the original planter mesh/material; generate all 13 leaves
   afresh. The atlas for the pot also contains original foliage pixels.
   The candidate is plant-local, not at the original scene location;
   measurements record the origin for re-placement. In our run Blender
   4.5.17 exported a readable GLB then crashed on shutdown. The script
   validates the exported mesh and records the exit status.
3. Rooftop garden: use the original Overgrowth `web/assets/house.glb`
   LOD0, native autonomous ivy with no-grow material tags, a separate
   native stroke-guided flowering vine along the roof parapet, and
   TreeGen fern templates at measured rooftop positions in simple
   planters. The diagnostic importer does not preserve the full
   architectural material appearance. No collision-free guarantee.
   The distant option replaces closeup ferns with native cards; it is
   not intended for close-range VR. LODs of the whole scene are not
   coordinated, and repeated instances are flattened in static export.

No generated meshes, source FBX, reference textures, original engine
archives, dependency binaries or test histories are included in the
canonical toolkit ZIP. Keep output geometry in separate transient
deliverables. The modelling scripts and native parameters are editable
and regenerate from original supplied inputs.

Historical v0.8 integration suite: **29/29 passed**. Run:
```
python -m unittest -v test_toolkit test_support test_overgrowth test_vine test_composition test_programming test_reference_organs
```
See `validation.json` and `test_results.log` for current validation.

### Refined authoring studies (v0.7)
Use the prior reference commission's `imported` directory, generated from the
original A_01 FBX, to isolate geometric and material changes:
```
python examples/authoring/reference_refinement.py results/reference/imported results/reference_refined
python examples/authoring/calathea_refinement.py results/calathea_refined
```
The reference study now measures midrib and left/right edge stations, uses
the upstream blade's `edge` callback for variable asymmetric width and a
measured constant fold, and uses measured petiole radii in the upstream
sweep. It does not reuse source foliage triangles. It generates two
variants: native procedural texture and an original atlas remap. The
latter remaps native grid UVs through interpolated source UV stations; it
requires the original reference texture, which is **not included** in the
toolkit. The original pot is retained. The remap is specific to the
A_01 atlas and native grid topology, not a general UV transfer algorithm.
The surface error diagnostic uses 15,000 area-weighted samples per foliage
mesh and symmetric nearest-sample distances (not exact Hausdorff distance).
In the tested original A_01 study, mean distance decreased from 17.87 mm
to 7.00 mm at 5,296 total triangles. Remaining discrepancies include leaf
roll, exact cross-section and petiole surface details.

The Calathea derivative retains the native tropical generator and decorates
its stem/blade callbacks for slightly separated petiole bases, rounder
upright blades and broader silvery-green bands. The 14-leaf specimen is
11,956 triangles. The regular native canopy remains an approximation;
it is not an accepted species reconstruction.

These examples use static diagnostic rendering and single-detail native
programs. They do not add another generator or a general-purpose atlas
transfer pipeline.

### Palm and bamboo reference transfer (v0.8)

The B_01 and C_01 commissions share `reconstruct_organs.mjs` rather than
requiring a new generator. Their source atlas conventions are identified
in `reference_organs.py`. UV-aware edge connectivity avoids merging
leaves that touch at a single vertex. The measurements encode lamina
cross-sections and tube centre/radius stations. Native `patch` generates
the lamina and native `sweep` generates the tubes. The native standalone
normalisation is reversed to preserve original world coordinates.

Run from the original source archive, with a working Blender:
```
python examples/authoring/reference_organs.py B results/palm --archives /path/to/archives --blender /path/to/blender
python examples/authoring/reference_organs.py C results/bamboo --archives /path/to/archives --blender /path/to/blender --compact
```
Or use `--imported path/to/imported` instead of `--archives` and
`--blender`. Output directories must not exist. B and C require the
supplied source atlas; the remapped material is applied to the final
`reconstruction.glb` and review, not the intermediate native plant.
The original source planters are retained. B contains nine frond
cards and nine swept stems. C contains 96 leaf cards, three main
canes and 26 small stems. Branch/stem end caps are omitted. B
remains alpha-card foliage, not explicitly modelled individual leaflets.
C retains joint ring samples. The UV-based tube remapping approximates
the original circumferential alignment. Do not claim a universal
reconstruction algorithm; other atlas layouts require inspection.

The `--compact` flag reduces native tessellation, not the finished
mesh. Both settings use the same measured station model.

| Asset | Original tris | Detailed tris | Compact tris | Detailed / compact mean distance |
|---|---:|---:|---:|---:|
| B_01 | 1291 | 2614 | 976 | 13.03 / 14.13 mm |
| C_01 | 2208 | 5344 | 1768 | 2.92 / 2.96 mm |

Distances use 22,000 deterministic surface samples per mesh,
symmetrically, excluding retained planters and omitted caps.
These are nearest-sample diagnostics, not exact surface distances.
All four final GLBs were independently reopened. No source reference
meshes or atlases are bundled. The meeting-room tree's skewed
branch UV layout and salon's compound scene were inspected, but
not reconstructed in this pass.

Native program input is now passed through an explicit local JSON
file, removing the OS per-argument size limit. This only affects
trusted `run_native` program execution; ordinary recipe JSON is unchanged.

### Meeting-room tree (v0.9)

`examples/authoring/reference_tree.py` measures the reference's 11
open-base, four-sided tapered woody branches via graph distance from
their boundary rings, independent of longitudinal atlas direction.
It orders cross-section samples along their UV seams and preserves
physical ring positions. Raw index connectivity separates 276 blades
and 276 petioles, including coincident leaves. The same native patch
authoring program regenerates both materials, without copying source
plant triangle connectivity. The original planter (260 triangles) and
two original albedo atlases are reused.

```
python examples/authoring/reference_tree.py results/tree --archives /path/to/archives --blender /path/to/blender --compact
```

Or use `--imported path/to/imported`. Omit `--compact` for the
higher-tessellation study. The supplied extraction targets this exact
reference topology; it is not a general branch skeleton inference
algorithm. The generated branch profiles are four-sided piecewise
linear sections, not a rounded or remeshed branch junction network.
The output retains world coordinates. The compact version has 5,072
triangles versus 5,624 source and 16,284 detailed triangles. Symmetric
nearest-sample mean distances (22,000 surface samples per mesh) for
compact wood and foliage are 1.68 mm and 3.66 mm. More tessellation
does not improve this fit. Both final GLBs were independently reopened.
Blender exported successfully but crashed on shutdown. The FBX vertex
colors not connected to material nodes were not exported by Blender.
The static preview is not a native PBR render.

### Salon vegetation (v0.11)

`examples/authoring/reference_salon.py` partitions the salon source by
XZ proximity (three spatially separated specimens) and UV-aware connected
organs. This is specific to the supplied FBX/atlas, not a general scene
segmentation or rose reconstruction method. The three specimens contain
2,980 blade cards, 149 smaller stems, one trunk, 70 blooms, 70 buds and
four coarse foliage clumps. Native patches regenerate laminae and
measured ring profiles (including a ten-sided trunk); the existing
native `bead` approximates the four coarse foliage clumps only. The
original pots/soil, 70 authored roses, 70 buds and single source atlas
are retained. All original flower positions, normals, UVs and indices
are preserved; the export marks these open petal surfaces two-sided.
606 tiny cap/isolated triangles remain omitted. The previous spherical
flower approximation is removed. This is a hybrid reference rebuild,
not procedural rose generation.

```
python examples/authoring/reference_salon.py results/salon --archives /path/to/archives --blender /path/to/blender
```

Or use `--imported path/to/imported`. Compact is the default; `--detailed`
increases blade tessellation (not evaluated in this pass). The output
contains one GLB and three individual specimens with independent multi-angle
comparisons, all in original world coordinates. The three compact
specimens have 28,508, 11,268, and 28,508 triangles (68,284 combined versus
80,690 original). All four compact GLBs were independently reopened.
The original rose/bud triangle total is 40,600. Verify flower geometry
with `PLANT_SALON_REFERENCE=/path/to/imported python -m unittest test_reference_salon`.
Do not sacrifice petal geometry for a triangle-count reduction.
Blender exported successfully and crashed on shutdown. Unused FBX vertex
colors were not exported. Native growth variation from these references
has not yet been demonstrated.

The shared native reconstruction program now accepts variable-sized ring
profiles and native beads. See `test_reference_salon.py` for regression
coverage. Current validation scope is recorded in `validation.json`.

## Independent growth-definition studies (v0.14)

`examples/authoring/independent_definitions/build.py` runs five authored botanical programs at two seeds, using the existing TreeGen geometry and material APIs without stock growth dispatch. See the example README and verification data. Reference measurement is welcome; source geometry copying and preset tweaking alone do not demonstrate new plant authoring. The studies are not certified reference-quality models.

## New growth forms (v0.15.1)

`examples/authoring/new_growth_forms/` contains four authored growth programs (pinnate fern, moth orchid, succulent and morning glory), two-seed builds, a Blender studio-review script and measured validation results. The examples use native brush surfaces and procedural materials, not existing species growth routines.

The flower refinement revises the orchid and morning glory definitions in place. It retains the fern and succulent definitions.

## Growth structures (v0.16)

`examples/authoring/growth_structures/` contains new independently authored pitcher, fountain grass and hydrangea growth programs, two-seed builds and validation results. No prior definitions are modified. Run `python examples/authoring/growth_structures/build.py results/growth-structures`.

## Aquatic, epiphytic and succulent forms (v0.17)

`examples/authoring/aquatic_epiphyte_succulent/` contains independently authored water lily, staghorn fern and flowering aloe growth programs. Run `python examples/authoring/aquatic_epiphyte_succulent/build.py results/aquatic-epiphyte-succulent`. See its README and verification JSON for scope and limitations.

## Fenestrated foliage, bracted epiphyte and weeping tree (v0.18)

`examples/authoring/fenestrated_epiphyte_tree/` contains independently
authored Monstera, flowering bromeliad and weeping willow programs, two-seed
builds and verification results. Run
`python examples/authoring/fenestrated_epiphyte_tree/build.py results/fenestrated-epiphyte-tree`.
Monstera uses actual geometric leaf perforations; the willow has high-detail
individual leaves. See the example README for limitations.

## Economical geometry (v0.19)

Run `python examples/authoring/economical_geometry/build.py results/economical`
after setup. Builds the authored broadleaf, palm and fern at two seeds, with
matched full-detail controls, economy meshes and (for palm and fern) compact
meshes. Existing authored growth code is reused. Set `parameters.economy`
to `true` for economy or `"compact"` for the lower-detail palm and fern.
Omit it for the original detail. No source geometry or external baked cards
are used. The reduced variants use the identical generated texture maps,
opaque material and organ counts. The native blade's very narrow terminal
rows are collapsed, unused vertices removed and attachment origins follow
the sampled host stem. Broadleaf preserves a central crease; palm and fern
reduce the transverse samples to one interval on the small leaflets. Compact
leaflets use two triangles each and are visibly more angular close up.

| Plant | Full triangles | Economy | Compact |
|---|---:|---:|---:|
| Broadleaf | 3560–3744 | 596–624 | — |
| Palm | 27916 | 3400 | 1780 |
| Fern | 27420 | 3540 | 1950 |

The test verifies indexed geometry, nondegenerate triangles, nonzero normals,
opaque material, actual exported triangle/vertex counts and unchanged atlas
bytes. All 16 GLBs verified; a repeated seed-91 build produced eight byte-identical
GLBs. All 931 TreeGen source files matched the supplied archive.
This is a geometry optimisation study with diagnostic previews, not a GPU
benchmark or full PBR review. Fine curvature is lost in the compact versions.
The older surface tubes are still open at their ends. No automatic engine LOD
chain or renderer-specific shaders are included. Other species keep their
existing high-detail definitions. Full cross-engine regression not rerun.

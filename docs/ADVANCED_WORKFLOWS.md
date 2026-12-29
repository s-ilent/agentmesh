# AgentMesh — headless modelling toolkit

For routine model refinement, start with [AGENT QUICKSTART](../AGENT_QUICKSTART.md).
The specialist notes below preserve earlier API guidance and qualification history.

Target: Blender 4.5.17 LTS Linux x64, CPU-only selected-to-active bake.
This is an initial toolkit and synthetic validation fixture, not a production asset.
The ZIP deliberately contains no upstream archives, binary libraries, .blend files, GLB exports or baked textures.

## Reproduce

Use the existing acquired `blender-agentic-acquisition(1).zip` and a complete Blender runtime. No install, global addon registration, or internet is needed for Blender-side operations. Host audit needs Shapely 2.1.2 and Trimesh 4.11.1 (tested versions, provision separately).

```sh
python3 tools/prepare.py 'blender-agentic-acquisition(1).zip' ./external-pipeline
export AGENTMESH_PIPELINE_SRC="$PWD/external-pipeline"
env -u LD_PRELOAD /path/to/blender -b --factory-startup --python-exit-code 1 --python tools/fixture.py -- ./build
python3 tools/audit.py ./build
```

`tools/prepare.py` validates the acquired source archive SHA-256 and extracts only the Python pipeline modules and MIT license into the chosen external directory. The pin is `ruykin/blender-asset-pipeline@6907ccf268e47b8bb836de587e805affc168a7f6`. Run from the directory containing this README. Keep `build/` and `external-pipeline/` out of source control.

## Modules

* `agentmesh.core`: explicit active-object selection; qualified upstream primitive and bevel functions via `upstream()`; native exact Boolean, triangulation, BMesh diagnostics, unique UV charts, tangent-preserving glTF export, CPU selected-to-active texture baking, projection-hit measurement, LOD candidate.
* `agentmesh.host`: Shapely footprint clearance, UV triangle overlap analysis, GLB structural check.
* `tools/fixture.py`: synthetic 180 x 100 mm hardware module with independently constructed donor and runtime shapes. Stamped depressions and knob flutes are physical donor details. Paired parts are exploded during projection, then restored by vertex group identity. Weighted normals and explicit UV0/UV1 selection. Albedo, tangent normal, roughness and metallic maps; separate hit mask. Exported GLB uses UV0 for material textures and UV1 for independent lightmap charts. LOD1 candidate stays out of export.
* `tools/audit.py`: fail-fast assertions plus Trimesh re-import of exported geometry; saves machine-readable qualification results.
* `reports/`: compact qualification and historical evidence index. Raw fixture measurements and Blender logs are local outputs, not bundled.

## Boundary conditions

A fixture pass is not a production signoff. UV overlap checks do not measure chart padding or mip error. The hit mask does not prove correspondence/normal accuracy. Joined geometry is multiple closed shells. The fixture uses conservative unique smart-project charts, not a replacement for existing hierarchical packing and exact-content reuse. No source fonts/graphics were needed for the synthetic fixture. Khronos glTF Validator was not invoked. Manifold and meshoptimizer are now optional backends. See the qualification below. OmooNodes, Simple Collider and other separately qualified tools are not required. Default LOD uses Blender Decimate unless AGENTMESH_MESHOPT is explicitly provisioned; LOD candidates are never exported by fixture.py.

## License and provenance

This package contains new wrapper/test code, not redistributed third-party code. Upstream pipeline is MIT; its full license is extracted alongside its modules. Shapely and Trimesh are separately provisioned host dependencies. See the previous qualification reports for other candidates.

## Native backends (0.2)

Build both native backends offline with a host C++ compiler, CMake and Ninja:
```sh
python3 tools/prepare_native.py 'blender-agentic-acquisition(1).zip' ./external-native
export AGENTMESH_BOOLEAN="$PWD/external-native/agentmesh-boolean"
export AGENTMESH_MESHOPT="$PWD/external-native/meshoptimizer/build/libmeshoptimizer.so"
env -u LD_PRELOAD /path/to/blender -b --factory-startup --python-exit-code 1 --python tests/test_native.py -- ./native-test
python3 tools/audit_native.py ./native-test
```
Run the existing fixture/audit with these variables set to exercise the optional meshoptimizer LOD path. All native builds are external. `tools/prepare_native.py` verifies the exact source archive digests, uses the same configure/build flags exercised in qualification and compiles the small C++ bridge. Use a fresh workspace. Source versions: Manifold 4.1.0-alpha.0 (`c87cff308adb0a5d7386f5444871daaaf68b1c52`), meshoptimizer 1.3 (`67a14bf4845963b35b67f857234ab3baf62260d9`). Retain upstream license files in external directories; this archive does not redistribute upstream code.

```python
from agentmesh.blender_native import solid_boolean, lod_mesh
new, provenance = solid_boolean(body, cutter, cut_material=metal)
candidate, metrics = lod_mesh(runtime, ratio=.5, max_error_m=.0001,
                              max_sampled_distance_m=.0002)
```
`solid_boolean` is a non-destructive pre-UV operation on clean closed, consistently oriented solids, returning a new object in world coordinates. Material indices are mapped through source face and original-run provenance. Inputs with UVs, vertex groups, custom normals or arbitrary mesh attributes are refused. Before using results in further boolean operations, explicitly archive/remove the per-face provenance attributes if they are no longer needed. No automatic normal/UV transfer is implied. Empty results fail without modifying inputs.

`lod_mesh` creates a separate candidate retaining existing vertex positions, original per-corner UVs, normal values (subject to Blender encoding), material groups and vertex group weights. It rejects unsupported attributes and negative transforms; do not use on skinned, shape-key or modifier-dependent meshes. It locks attribute splits, boundaries, coincident disconnected vertices and vertex-group transitions, checks protected edges and topology signature, and samples geometry both ways. The combined weighted simplification error is not a Hausdorff certificate. The sampled distances are not a proof of global error bounds. Output may not achieve the requested ratio; `status=no_reduction` is not a useful LOD. UV overlap audit, bake/tangent/mip quality, importer checks and visual review remain mandatory before production use. This is not a replacement for separately authored low-poly meshes.

## Procedural construction (0.3)

Provision the pinned OmooNodes, BoltFactory, Tissue, Simple Collider and NodeToPython archives separately. `tools/prepare_construction.py` checks their SHA-256 before extracting with Python's data filter; no upstream code is redistributed in this package. Do not provision untrusted archives or globally enable addons.

```sh
python3 tools/prepare_construction.py 'blender-agentic-acquisition(1).zip' ./external-construction
export AGENTMESH_CONSTRUCTION_SRC="$PWD/external-construction"
env -u LD_PRELOAD /path/to/blender -b --factory-startup --python-exit-code 1 --python tests/test_construction.py -- ./construction-test
env -u LD_PRELOAD /path/to/blender -b --factory-startup --python-exit-code 1 --python tests/test_node_roundtrip.py -- ./construction-test/node_export/AgentMeshRepeat.zip
```

Use fresh output directories for reproducibility. These are object-mode helpers; selection and active object may change. Node export uses an isolated empty directory and updates the export addon's scene options. `repeat_mesh` creates realized geometry, so explicitly budget the generated triangles; use `apply=False` for editable modifiers. Count and step are exposed as node-group inputs in metres. The fixture verifies 21 closed ribs, 252 triangles, 102 mm wide. The generated graph was reconstructed in a new process without OmooNodes and tested at a different count (7).

```python
from agentmesh.construction import box, repeat_mesh, bolt_donor, screw_runtime
rib = box("Vent rib", (.002,.052,.003), (-.05,0,.027), plastic)
repeat_mesh(rib,21,(.005,0,0),apply=False)
donor = bolt_donor("Screw donor",diameter=.003,length=.006,
    head_diameter=.0055,head_height=.003,pitch=.0005,minor_diameter=.0024)
proxy = screw_runtime("Screw visible head",diameter=.0055,height=.003,top=(0,0,.009))
```

BoltFactory's 48-segment Allen-head variant produced 84 boundary edges along the recess rim. The 36-segment variant passed; the wrapper restricts resolution and checks for non-manifold/degenerate faces and positive volume before returning a donor. This does not prove no self-intersections or validate all dimensions. Screw runtime meshes deliberately contain no thread geometry. Align visible surfaces, isolate donor/runtime parts, bake and review actual normal-map results before deployment. This fixture does not bake the screw recess.

`dual_pattern` calls Tissue's dual operator on a copy; it passed a closed icosphere test. It is not a perforation, grille or thickness generator by itself. `enclosing_sphere` calls Simple Collider's internal Welzl solver on normalized world coordinates, restores the random state and expands the radius as needed to enclose every input vertex. It returns parameters, not an engine collider object. It is not a proof of minimum radius. `export_node_source` exports a geometry group through NodeToPython, and the fixture recompiles and evaluates it in a clean Blender process.

The existing 0.2 reports remain prior regression evidence. This pass reruns only the new construction and round-trip fixtures, not the previous full bake or native backend test suite.


## 0.4: procedural materials and linked shader channel baking

No external addon is needed for these recipes; the native Blender 4.5.17 node API is used rather than introducing an unqualified material authoring stack. The defaults are plausible starting values, not measured material data. All recipe colours are linear RGB; the albedo PNG is sRGB and scalar/normal PNGs are Non-Color.

```python
from agentmesh.materials import material, add_surface_graphic, bake_channel
abs_material = material("Case plastic", "abs", color=(.105,.115,.12),
                        feature_m=.00065, relief_m=.000018)
metal_material = material("Faceplate", "brushed_metal", stretch=(.1,1,1))
# graphic is a caller-provided image, mapped by its own named UV set.
add_surface_graphic(abs_material, graphic, "Surface", opacity=1.0)
roughness = bake_channel(low, high, "Roughness", "roughness.png",
                         uv_name="UV0", size=1024)
```

Recipes: ABS, brushed metal (directional grain, not an anisotropic BRDF), rubber, powder coat. Feature periods and relief are in metres, assuming applied scale and stable object coordinates. If joining/exploding parts, preserve mapping via a dedicated reference object or explicit coordinate attribute before baking; the fixture tests separate planar objects only. Printed detail is alpha-composited into base color, not modeled or applied as relief. Use properly typeset supplied graphics, not generated lettering. The linked-channel helper copies donor materials, evaluates the directly connected Principled input via emission, and restores material slots and active UV after success/failure. It is deliberately limited to one direct Principled shader per donor material and base color/roughness/metallic; it does not flatten arbitrary BSDF mixing or pack a PBR atlas. Existing constant-only helper is unchanged for regression compatibility.

Run the test in a fresh output directory:

```sh
env -u LD_PRELOAD /path/to/blender -b --factory-startup --python-exit-code 1 --python tests/test_materials.py -- ./material-test
```

Fixture: four 40 x 30 mm planar swatches, 128px bakes, explicit UV layer, alpha-composited graphic, normal maps and repeated roughness bake. The entire chart interior reproduced exactly; outside-chart padding/background pixels differed (full PNG not byte-identical). Do not use the resulting padding as evidence of mip safety or deterministic full-atlas generation. The brushed-metal normal variation was below the chosen .003 per-channel standard deviation threshold at 128px; the other three exceeded it. This threshold is a detection control, not a perceptual quality guarantee. Production assets need final-resolution and mip tests. No full previous regression suite rerun in this pass.


## 0.5: deterministic atlas padding and paired mip audits

Host-side `agentmesh.atlas` uses NumPy 2.3.5 and SciPy 1.17.0 (tested versions), and the test uses Pillow. No Blender addon or new binary is bundled. The audit uses identical physical sample locations, linear-light colour/emission, vector-normal filtering, integer box mips and bilinear sampling; chart statistics and footprint contamination are distinct measures.

```python
from agentmesh.atlas import padding_map, apply_padding, paired_audit
mapping = padding_map(chart_raster, measured_hit_mask, radius=24,
                      reservations=reserved_chart_raster)
padded = apply_padding(raw_channels, mapping, channel_background_values)
report = paired_audit(old_channels, padded, semantics,
                      old_owner, mapping[0], physical_chart_ids,
                      old_uv_samples, new_uv_samples, levels=5,
                      families=chart_family_map)
```

Arrays use top-left raster origin; UVs use Blender bottom-left. Integer chart IDs are positive, zero means background. Chart raster, measured projection mask and optional per-chart reservations must be supplied by the caller/packer; never infer coverage from colour or alpha. Invalid chart hits are refused rather than filled. The nearest valid chart texel map is shared across all channels and uses the pinned SciPy Euclidean distance transform. Interior texels are untouched, native bake margins and background are discarded, and out-of-radius texels receive explicit per-channel background. Reservations restrict ownership; no claim of geodesic dilation. Without reservations, nearest-seed assignment is used and does not certify mip safety. The tie ordering is that of the pinned implementation, not a cross-platform determinism claim.

`paired_audit` requires corresponding physical samples and the same canonical owner ID per sample in both layouts; do not use independent random samples or infer equivalence from UV island geometry. For declared exact-content reuse, normalize to the same canonical content owner IDs and retain physical samples separately if required for weighting. Supply a separate mapping or audit if physical chart IDs differ from ownership IDs; the current API uses one ID for both. No tangent basis rotation, packing, texture rotation, or automatic reuse. Channels use "srgb" (RGB only), "normal" (RGB only), or "linear" (scalar or multichannel UNORM/float); convert alpha and packed channels explicitly before use. Values must be in [0,1] or unsigned normalized integer. Per-channel errors are mean absolute linear-channel error or normal angle in degrees; zero/cancelled vector samples are flagged with 180 degrees. `previous` and `repacked` compare against original level zero, while `layout_delta` compares the two same-level samples directly. The min/max positive-owner and background-presence footprint model detects any nonzero foreign/background contribution; counts are not weighted contamination fractions. Family means average chart means, not texel counts. Explicitly check all relevant chart tails rather than trusting global mean. Only even mip reductions and clamp addressing are implemented; no compression, trilinear, anisotropic, alpha-aware filtering, Unity importer, or perceptual quality guarantee. Full chart rasterization, physical mapping extraction, production integration and official Khronos validation remain outstanding.

Run after generating the 0.4 swatches with `tests/test_materials.py`:
```sh
python3 tests/test_atlas.py ./material-test ./atlas-qualification.json
```
Qualification used existing actual Blender swatch PNGs, a synthetic rearrangement of four 112x112 chart interiors in two 512x512 layouts, 50,176 physical samples, and a synthetic 2048x2048 scale control (273 charts, 214,032 samples, seven levels, one scalar channel). Deliberately changed native padding produces identical corrected arrays; the actual repeated roughness PNGs were already equal after 8-bit quantization, so that comparison is not evidence of repairing real PNG differences. Previous floating-point padding inconsistency remains documented. This pass does not rerun Blender bakes or the earlier full regression suite; no production atlas was changed.


## 0.6: actual bake/atlas/export integration

Use a new output directory. The three-process path keeps Blender's bundled Python
separate from the host SciPy/Shapely/Pillow environment.

```sh
env -u LD_PRELOAD /path/to/blender -b --factory-startup --python-exit-code 1 --python tests/test_atlas_pipeline.py -- ./panel-test
python3 tools/finish_atlas.py ./panel-test/raw ./panel-test/finished --radius 12 --levels 5
env -u LD_PRELOAD /path/to/blender -b ./panel-test/stage.blend --python-exit-code 1 --python tools/export_panel_fixture.py -- ./panel-test
python3 tests/test_atlas_pipeline_host.py ./panel-test
```

`agentmesh.chartmesh.mesh_charts` extracts mesh-edge-connected UV charts with
exact endpoint UV equality. `raster_charts` labels pixel centres, refuses missing
chart seeds, conflicting labels, and degenerate/outside UV triangles.
Host `tools/finish_atlas.py` independently checks continuous overlap with Shapely,
checks stage input digests and rerasterizes chart geometry, then rejects missing
measured coverage. It writes deterministic corrected PNG arrays and a conventional
RGB metallic/roughness map (R=255, G=roughness, B=metallic), with a paired mip
audit before/after padding in the same layout. Do not treat this as a repack
correspondence solver. Explicit reservations can be supplied via `--reservations`
as a NumPy label raster; exact reuse and rotation are not supported. Coverage
is separate white-emission projection with zero bake margin, threshold >0.5.
No silent repair or tolerance for missed chart centres. Chart IDs are tied to
the mesh's polygon ordering. UV1 is not padded or reused.

`agentmesh.atlas_pipeline.stage(low, high, folder, uv_name="UV0", ...)` writes
raw zero-margin channels and coverage evidence. Caller must establish isolated
corresponding meshes and stable donor mapping. `attach` verifies geometry
fingerprint (local positions, triangle vertices, UV and chart IDs) and corrected
texture hashes before wiring textures. This fingerprint is not a full mesh,
normal, transform or scene integrity signature. Caller must preserve other
state. Fixture scripts save a transient .blend for cross-process handoff.
`tools/audit_atlas_export.py` checks embedded RGB pixels, tangent and UV attributes,
texture coordinate set, one primitive/material, UV1 overlap and Trimesh import.
The exporter still emits a multiple-texture-node warning; pixel comparison
of all three embedded PNGs was exact.

Four actual procedural-material panels, eight triangles, four charts, 256²
atlas: 27,648/27,648 projected centres; 17,696 padding pixels; identical output
hashes and audit on repeat from the same raw data. No foreign/background
footprint through mip 3 after padding. Planar fixture, not a hardware signoff.
The existing hardware fixture supports a strict staging attempt:
```sh
AGENTMESH_ATLAS_SIZE=2048 env -u LD_PRELOAD /path/to/blender -b --factory-startup --python-exit-code 1 --python tools/fixture.py -- ./hardware-test --atlas-stage
```
It was rejected at 512 and 1024 because 12 and 1 of its 66 charts, respectively,
had no pixel centres. At 2048 every chart had a seed but 1 of 2,658,792 expected
projection centres was missing (chart 13); the rejection remains intentional.
No finished hardware asset was produced. Investigate the edge/coverage
convention and chart layout before relaxing any rule.

Official Khronos validation: `node tools/validate_khronos.cjs /absolute/path/to/gltf-validator asset.glb report.json`.
Provision an approved compiled official module separately; the pinned upstream
archive contains Dart source only, and neither Dart nor a cached compiled npm
package is available. The wrapper was syntax checked but not run against the
official validator. Structural/Trimesh/texture comparisons do not replace
Khronos conformance or Unity import validation. Earlier full regression suite
not rerun. No model, texture, .blend, binary or upstream source included.


## 0.7 — explicit part-aware chart construction
`agentmesh.uvquality.seam_unwrap(obj, "UV0", part_types, margin=.015)`
is an opt-in pre-bake operation for axis-aligned rigid box and Z-cylinder
components with one `PART_` vertex group per vertex. Explicitly declare each
group's type; it is not an arbitrary mesh classifier. It temporarily marks
seams, uses Blender angle-based unwrap, averages island scales and packs with
fractional margin. It restores seam flags but changes active UV/selection.
Use the strict raster and host continuous overlap gates before accepting a
candidate. Existing UV layers are not overwritten. Do not use this after
normal baking. `quality` measures chart sample counts, triangle density and
singular-value stretch. `missing_edge_diagnostics` reports a bounded list of
missing samples and triangle-edge line distances; no coverage waiver.

Reproduce from a fresh output directory (set AGENTMESH_PIPELINE_SRC as above):
```sh
env -u LD_PRELOAD /path/to/blender -b --factory-startup --python-exit-code 1 --python tests/test_uvquality.py -- ./uvtest
env -u LD_PRELOAD /path/to/blender -b ./uvtest/candidate.blend --python-exit-code 1 --python tests/test_uvquality_bake.py -- ./uvtest
python3 tools/finish_atlas.py ./uvtest/raw ./uvtest/finished --radius 12 --levels 5
env -u LD_PRELOAD /path/to/blender -b ./uvtest/stage.blend --python-exit-code 1 --python tools/export_atlas_fixture.py -- ./uvtest
python3 tests/test_uvquality_host.py ./uvtest
```
512² fixture: 66 -> 27 UV0 charts, 12 -> 0 absent charts, 0 -> 159 minimum
sample count, 175,882/175,882 projected centres, 612 triangles, both UV layers
continuous-overlap-free. Three embedded GLB textures exactly match finished
PNG pixels. Repeat candidate geometry/UV arrays identical. Prior missed
2048 sample lies 0.000858 pixels from a UV edge line; possible rasterization
discrepancy, not proven. New layout does not require a tolerance.
At mip 2, 8,279 of 175,882 sampled centres have foreign-chart contribution;
do not treat coverage or occupancy as mip-quality certification. No paired
physical appearance comparison between the old/new unwraps; exact content
reuse and production integration remain outstanding. No official
Khronos or Unity validation, no full prior regression suite rerun.

## Content-aware repacking (0.8, host candidate only)

`agentmesh.repack.repack` offers deterministic non-rotating MaxRects-style
rectangle packing at the original atlas resolution. Material-family ordering
and distance-aware placement are heuristics, not guaranteed optimal hierarchical
block packing. `tools/repack_atlas.py` verifies stage hashes and emits candidate UV0,
texture images and an audit without altering the accepted stage or UV1.
The existing attach path intentionally refuses these candidate manifests.
Review paired mip metrics and render/import before implementing a production
attachment path. Example:

```sh
python3 tools/repack_atlas.py ./build/raw ./candidate families.json --padding 2 --mode family
python3 tests/test_repack.py ./build/raw --report ./repack-qualification.json
```

Supply a JSON object mapping physical chart IDs to material-family strings.
All runtime channels must be included in the equivalence proof; the CLI is
limited to the four stage-v1 channels. Reuse requires exact oriented triangle
layout relative to integer bounds, identical coverage mask and byte equality
of every supplied channel, plus exact coincident UVs after float32 storage.
No rotation, reflection, scale, approximate similarity or inferred matches.
Existing physical chart IDs remain distinct in audit statistics, even when
sharing storage. Reject unprojected source pixels, impossible layouts and
continuous overlap among canonical chart triangles. Float32 relocation is
bounded to 0.0001 pixel and 0.0001 relative UV Jacobian error; report actual
values. Continuous shading equivalence is not established by these bounds.

The hardware stage from 0.7 (27 charts, 175882 samples) was used unchanged.
All four candidate variants preserve pixel-centre samples at mip 0; no exact
reuse was found. Both heuristics fit a 2 px rectangular reservation but
failed at 3–8 px. The optional shared nearest-chart dilation beyond reservations
improved quality versus reservation-only dilation. It is inappropriate if the
caller requires strict external reserved-region ownership. Family assignments
in the fixture are heuristic coarse albedo/metallic bins, not authored
material IDs. The family/extended candidate reduced several scalar/color mip
errors but normal error regressed at mips 1 and 4; retain the 0.7 default.
Synthetic exact reuse test: 4 physical charts -> 3 stored, 256 -> 192 occupied
pixels; one-byte changes in each channel prevent reuse; different triangulation
also prevents reuse. No fresh bake, Blender attachment, glTF export, actual
Unity compression or renderer comparison was performed in this pass.
Report: `repack-qualification.json (historical; see reports/history.json)`.


## Hierarchical atlas candidates (0.9)

`--mode hierarchy` adds explicit exclusive material-family rectangles and
nested subgroups. Canonical charts within each family are sorted by Morton
code of their original atlas bounding-box centres and split into contiguous
groups of configurable count. The source atlas coordinates are only a proxy
for locality, not physical mesh positions. Subgroups and family blocks use
fixed-orientation shape portfolios and a bounded deterministic beam search;
a no-fit result is not proof that no feasible packing exists.

```sh
python3 tools/repack_atlas.py ./build/raw ./hierarchy-candidate families.json --mode hierarchy --padding 2 --subgroup-size 8
python3 tools/sweep_atlas.py ./build/raw families.json ./hierarchy-comparison.json --subgroup-sizes 2 4 8 16
python3 tests/test_hierarchy.py
```

The sweep runs every candidate on the same verified input, compares against
0.8 family mode, and flags regressions in chart-weighted mean and worst-chart
mean for every channel and mip. It never installs a candidate. Family/subgroup
rectangles constrain packing; extended dilation can still cross their empty
regions. Use --reserved-only to retain chart-local padding ownership. Exact
reuse, no rotation, float32 drift bounds, projection checks and UV1 isolation
are unchanged. The candidate attachment/export path remains unqualified.

The 24-chart synthetic paired appearance fixture found no strict improvement
across all audited metrics for subgroup sizes 2, 3, 4, 6 or 8; size 8 improved
all four mean errors at mip 4 but regressed some other levels. A separate
273-chart/9-family rectangle stress test at 512² passed containment,
non-overlap, Morton membership and input-order determinism. This is a
packing-only stress test, not a bake or physical appearance test. 0.8
synthetic controls were rerun. The 0.7 hardware raw stage was unavailable;
no new Blender bake, export, Unity or Khronos qualification was performed.
See `hierarchy-qualification.json (historical; see reports/history.json)`.


## Physical locality and preview attachment (0.10)

The verified stage CLI supplies triangle vertex indices and mesh-local positions
to the hierarchical packer. It groups canonical charts using area-weighted
physical centroids, 3D Morton seeds and a deterministic greedy distance over
position and per-channel mean/std texture features. `--content-weight 0`
uses spatial proximity and `1` uses only texture feature distance after the
spatial seed. Material family boundaries and exact alias rules are unchanged.
Features are coarse global statistics, not edge-aware or a proof of appearance
similarity. The positions are the staged mesh's local coordinates; exploded
bake arrangements do not represent assembled proximity. A separate assembled
coordinate mapping remains future work.

New schema-2 candidates can be replay-certified by `tools/certify_candidate.py`.
The host recomputes UV coordinates, all four texture channels, packed MR and
audit results from the original verified stage. The certificate is a local
trusted record, NOT a signature or renderer approval. New stages include an
attachment digest covering source UV layers, corner normals, polygon material
indices and object transform; older stages need restaging for preview attachment.
`agentmesh.repacked_attach.attach_candidate(..., preview=True)` checks hashes,
physical triangle/vertex identity, source digest, float32 UV readback and
tangent frame preservation on a mesh copy before committing the object data
pointer. UV1 is unchanged. The original mesh datablock is retained.
Do not use this for arbitrary animated or modifier-dependent meshes, or as a
production approval mechanism. Normal attachment for unique charts remains
available; schema-2 candidates require the separate preview API.

Reproduce using a fresh output directory:
```sh
python3 tests/test_locality.py
python3 tests/test_hierarchy.py --report ./hierarchy-regression.json
env -u LD_PRELOAD /path/to/blender -b --factory-startup --python-exit-code 1 --python tests/test_repacked_bake.py -- ./reuse-test
python3 tests/test_repacked_host.py prepare ./reuse-test
env -u LD_PRELOAD /path/to/blender -b ./reuse-test/stage.blend --python-exit-code 1 --python tests/test_repacked_attach.py -- ./reuse-test
python3 tests/test_repacked_host.py audit ./reuse-test
```

Real 256² CPU bake fixture: 27,648/27,648 projected centres, 4 physical
charts -> 3 storage charts, 27,648 -> 20,736 occupied texels. Preview
attachment had zero measured tangent delta and unchanged UV1, with all
three embedded GLB images matching the certified atlas. Negative controls
rejected missing explicit preview, changed geometry, changed UV1 and modified
texture; host replay independently rejected a changed texture with updated
hashes. The previous hierarchy synthetic controls were rerun. No full earlier
suite, hardware fixture, rendered visual comparison, Unity import or official
Khronos validation in this pass. Blender exported a shared sampler warning.
See locality-attachment-qualification.json (historical; see reports/history.json).


## Assembled-space and boundary-aware packing (0.11)
Pass explicit inverse explode translations in mesh-local metres via
`assembly.part_offsets` and `stage(..., assembly_offsets=offsets)`.
The offset array is included in the hashed geometry NPZ. Every triangle must
share a single translation; no rotation or deformation supported. The mapping
is caller-authored, not inferred, and is used for grouping only. The source
mesh digest and candidate geometry positions still refer to staged geometry.
Host replay uses the same hashed mapping. Old stages without the array fall
back to staged coordinates; older candidate manifests should be regenerated
before replay because descriptor defaults changed.

`--edge-weight` blends whole-chart and one-texel four-neighbour boundary
statistics (mean/std per channel in linear colour and normalized normal space).
The statistics are order-independent, not directional edge matching or a
proof of shading equivalence. No change to exact alias checks.

Reproduction:
```sh
python3 tests/test_assembly_locality.py
python3 tests/test_hierarchy.py --report ./hierarchy-regression.json
env -u LD_PRELOAD /path/to/blender -b --factory-startup --python-exit-code 1 --python tests/test_uvquality.py -- ./hardware
env -u LD_PRELOAD /path/to/blender -b ./hardware/candidate.blend --python-exit-code 1 --python tests/test_assembled_hardware_bake.py -- ./hardware
python3 tests/test_assembled_hardware_host.py prepare ./hardware
env -u LD_PRELOAD /path/to/blender -b ./hardware/stage.blend --python-exit-code 1 --python tests/test_assembled_hardware_attach.py -- ./hardware
python3 tests/test_assembled_hardware_host.py audit ./hardware
```
The real synthetic hardware fixture (6166 donor / 612 runtime triangles,
27 physical UV0 charts, curved knob and repeated feet) passed 175882/175882
projection centres at 512². The assembled mapping recovers 180 mm width from
the 2266 mm exploded arrangement. No exact chart aliases were found. Of 36
hierarchical fit trials, only subgroup size 2 at 0 or 1 px padding fit.
The edge-weight sweep at 1px compared to 2px family baseline is a comparison
of feasible layouts, not an isolated padding-controlled experiment. All
variants regress some mip metrics; keep accepted atlas. The edge-weight 1
preview was replay-certified, attached to a mesh copy, restored to assembled
positions and exported with exact UV1 preservation and verified embedded
textures. Max tangent vector delta on attachment 2.671e-5, after restoration
2.779e-5; corner normal delta after restoration 4.606e-5. Zero runtime
nonmanifold edges. No rendered equivalence, Unity or official Khronos
validation; full prior regression suite not rerun. The preview is not a
production replacement. Report: assembly-hardware-qualification.json (historical; see reports/history.json).


## Reference and detail budgets (0.12)
Establish the approved shape, dimensions and feature visibility before refining bake or atlas statistics.

- `reference_fit.calibrate(image_px, face_mm)`: normalized planar DLT.
  `residuals` compares explicitly named model/reference landmarks with
  caller-defined millimetre tolerances. `overlay_geometry` returns
  pixel positions for drawing residual lines. Calibration alone does not
  verify model shape; no hidden dimensions inferred.
- `detail_budget.patch_budget`: given physical patch extent, protected
  feature width and minimum samples at target mip, compute required
  isotropic density, core pixels and padded rectangular reservation.
  `atlas_lower_bound` checks necessary size/area conditions only; it is not
  a packing solver or a guarantee of contrast/readability.

Run `python tests/test_reference_detail_budget.py` for synthetic calibration and physical feature-budget checks. A sample-count criterion is not validated readability; test final appearance independently.

## External pre-bake UV engines (0.13)

All seven acquired source/wheel files were verified against the original pins,
recorded archive SHA256s and published wheel/sdist hashes; applicable pinned
license blobs were checked. Use `tools/prepare_uv_backends.py` with the acquired
archive to compile native xatlas and provision uvunwrap 0.3.0 and AutoUV
locally. No global install. Foil and PartUV are not installed or executed.

```sh
python tools/prepare_uv_backends.py /path/to/uv-backends-acquired.zip ./uv-engines
# Set PYTHONPATH to the two paths printed by prepare (wheel and AutoUV root).
python tools/bench_uv_backends.py ./hardware/seams.npz ./backend-results ./uv-engines/xatlas_cli --size 512 --padding 4
# Use existing tests/test_uvquality.py to generate hardware/candidate.blend and seams.npz.
env -u LD_PRELOAD /path/to/blender -b ./hardware/candidate.blend --python-exit-code 1 --python tests/test_backend_bake.py -- ./backend-results/uvunwrap_pack.npz ./backend-pack
python tools/finish_atlas.py ./backend-pack/raw ./backend-pack/finished --radius 12 --levels 5
env -u LD_PRELOAD /path/to/blender -b ./backend-pack/stage.blend --python-exit-code 1 --python tools/export_atlas_fixture.py -- ./backend-pack
python tools/audit_atlas_export.py ./backend-pack
# Repeat with uvunwrap_shape in a separate output directory.
python tools/compare_backend_mips.py ./comparison.json ./hardware/raw ./backend-pack/raw ./backend-shape/raw
```

`agentmesh.uv_backends` contains host adapters that return ordered per-corner
UVs without altering mesh topology. xatlas uses native C++ and checks xref;
uvunwrap checks input triangle correspondence and single page; AutoUV is
run with welding disabled and remaps output triangles by exact oriented
physical coordinates, rejecting ambiguous triangles. Use only before baking:
all engines may rotate/rescale/reparameterize charts. UV1 stays untouched.
Rectangular engine output is normalized isotropically into the square atlas;
requested padding is not a guarantee of identical effective gutter. The
uvunwrap `seams` adapter option currently uses source chart IDs as face
material barriers, not explicit seam flags. Its chart pack option also
normalizes chart density; do not use for already-budgeted local detail
charts without validating protected densities. Candidate files are not
accepted repack manifests and cannot be attached to a previous bake.

Existing hardware fixture, 512² (612 runtime triangles):
- Existing seam unwrap: 27 charts, 175882 occupied texels, p95 stretch 1.228.
- uvunwrap existing-chart shape pack: 27 charts, 204715 texels, p95 1.228.
  Full bake, padding, export, and texture equality/reimport checks passed.
- uvunwrap auto shape: 39 charts, 203188 texels, p95 1.084. Full pipeline passed.
- xatlas existing-chart pack: 27 charts, 199214 texels; 2 missed projection
  centres. AutoUV: 14 charts, 135986 texels; 3 missed centres and max stretch
  15.374. Strict bake rejection remains in place. Other variants geometry-only.
All nine candidate/control cases repeated exact stored UV arrays; continuous
UV overlap and subpixel chart checks passed. No source geometry changes.

Paired rebake audit: 175882 corresponding control pixel-centre samples, no
excluded samples. Scalar/colour errors measured against control mip0; normals
compared to each layout's own mip0 since tangent frames differ. Both uvunwrap
variants pass the chart-mean and worst-chart-mean no-regression gate for
these metrics at mips 0–5. This does not certify world-space normal equivalence,
rendered appearance, Unity texture compression, or equal density/gutter.
No production asset rerun, no separate Blender concave-only test.
See `uv-backends-qualification.json (historical; see reports/history.json)`. Prefer uvunwrap existing-chart
packing as an optional pre-bake candidate, not an automatic replacement.


## Preferred pre-bake packing and planar surface stamps (0.14)

For existing unique authored charts, use `uvunwrap 0.3.0` via the pinned
acquisition archive. The optional `preferred_pack` API checks chart
partition, topology correspondence, float32 UV readback, continuous UV
validity and texel-centre presence. `tools/pack_prebake.py` produces a new NPZ and
local integrity receipt; `agentmesh.uv_apply.apply_prebake(obj, candidate,
pre_bake=True)` applies on a mesh copy, checks the source UV0/geometry digest,
retains the previous mesh, and preserves all other UV layers. Explicitly
rebake every dependent map; this does not detect whether the caller has
already baked a material. Use only for trusted local pre-bake candidates.
No accepted asset is modified automatically. Material-family grouping,
exact-content reuse and paired mip review remain separate steps.

`agentmesh.surface_stamps` provides analytic surface stamps. `Stamp` uses an explicit receiver face list, physical
centre, orthogonal axes and support rectangle, in local metres. The API
validates full rectangle coverage by planar receiving faces and conservatively
rejects every projected opaque blocker in front of the plane. External
blocker triangles must be supplied by the caller. Unique non-overlapping UVs
only. Inputs are top-left UVs (glTF convention), vertex normals and tangents,
RGB8 albedo/normal/packed metallic-roughness and optional emissive. Evaluators
return alpha plus selected linear PBR fields and optional physical height
slopes. Supersampling, linear-light colour, tangent-space additive slopes,
and nearest chart-owned gutter updates preserve unaffected channel bytes.
`rgba_art` consumes caller-rasterized supplied graphics (no fonts bundled).
`ink_rectangle` and `screw` are reusable evaluators; the screw is the original
analytic shape, not a measured physical part. Normal slopes require
forward-facing baseline normals. No curved projection, multi-material GLB
adapter, repeated UV reuse, hidden mesh inference, normal replacement, or
cross-object blocker discovery. Overlapping stamp samples must be explicitly
combined by the caller. Use the same padding ownership convention/radius as
the original atlas. No atlas resampling or density change.

`agentmesh.stamp_glb.write` provides a deliberately restricted one-primitive,
one opaque material, untransformed static GLB adapter; only embedded image
buffer views are replaced, other buffer view contents remain byte-identical.
Surface-stamp output is a candidate, not a replacement for accepted assets.
Do not assume unchanged geometry implies good detail contrast. Use
`detail_budget.patch_budget` before stamping and actual paired physical
contrast measurements after baking. Use the general-purpose detail-local partitioning tools where appropriate.

Reproduction (use the pinned AgentMesh pipeline dependency and Blender 4.5.17):
```sh
python tools/prepare_uv_backends.py uv-backends-acquired.zip ./uv-engines
blender -b --factory-startup --python-exit-code 1 --python tests/test_uvquality.py -- ./hardware
PYTHONPATH=./uv-engines/wheel python tools/pack_prebake.py ./hardware/seams.npz ./preferred.npz
blender -b ./hardware/candidate.blend --python-exit-code 1 --python tests/test_preferred_pack.py -- ./preferred.npz ./fresh
python tools/finish_atlas.py ./fresh/raw ./fresh/finished --radius 12 --levels 5
blender -b ./fresh/stage.blend --python-exit-code 1 --python tools/export_atlas_fixture.py -- ./fresh
python tools/audit_atlas_export.py ./fresh
python tests/test_surface_stamps.py ./fresh/finished.glb ./fresh/stamped.glb
```
Clear LD_PRELOAD if required. The new preferred path was freshly baked and
exported, with 204715/204715 covered centres, 27 charts, 612 triangles,
unique unchanged UV1 and three embedded texture pixel matches. Stamps on
that actual baked fixture: 66 printed rule pixels, 92 covered pixels per
screw, 237 albedo pixels changed, 124 normal pixels changed, 174 packed MR
pixels changed, all geometry bytes and UV1 preserved, Trimesh reimport 612
triangles. Knob blocker, external blocker, outside footprint, reversed face,
and overlapping stamp negative controls rejected. Thin wide printed-rule
control (20 x 0.5 mm, 4 px/mm) covers exactly 160 texels; normal and MR
unchanged. Supplied RGBA premultiplication and tangent handedness controls
passed. Two slots pass the 0.02 contrast threshold at mips 0 and 1; neither
passes mip 2. This is a failure of detail allocation, not a reason to upscale
the whole atlas. No production speaker rebuild, Unity/compression, matched
render or Khronos qualification. Prior full suite not rerun.
See `surface-stamp-qualification.json (historical; see reports/history.json)`.


## Detail-local pre-bake surface partitioning (0.15)

`agentmesh.detail_split.split` accepts explicit planar patches, authored
feature budgets and allocated cells. It partitions existing triangulated
receiver faces with constrained Delaunay triangulation, interpolating source
UV1 and corner normals. No decal planes, duplicate surfaces, or new material
slots. Source topology keys deduplicate shared edge vertices; rejects
nonconforming edge incidence, face area changes, overlap and subpixel charts.
Only closed manifold explicit static meshes with patches strictly inside a
connected coplanar receiver are supported. This is not a general curved
surface cutter. Stamp footprint and obstruction checks remain separate.

The base is the existing validated uvunwrap layout, isotropically scaled
into 400x400 of the 512x512 atlas. Two protected 96x96 cells with 79x79 core
and 8px gutters reserve 7.9px/mm for the screw stamps. Full-atlas uvunwrap
repacking was tested: it normalized the local density back to 1.572px/mm
and was rejected. This is why detail cells are explicitly reserved.
Feature resolution is not inferred from overall occupied area.

Reproduce from the 0.14 preferred-pack hardware stage.blend (the original
high donor must still exist). Use the pinned Blender and uvunwrap host
environment described above. In an empty work directory:
```sh
env -u LD_PRELOAD blender -b /path/to/0.14/stage.blend --python-exit-code 1 --python tools/extract_detail_source.py -- ./detail/source.npz
python tests/test_detail_split.py ./detail
env -u LD_PRELOAD blender -b /path/to/0.14/stage.blend --python-exit-code 1 --python tests/test_detail_split_bake.py -- ./detail
python tools/finish_atlas.py ./detail/raw ./detail/finished --radius 12 --levels 5
env -u LD_PRELOAD blender -b ./detail/stage.blend --python-exit-code 1 --python tools/export_atlas_fixture.py -- ./detail
python tools/audit_atlas_export.py ./detail
python tests/test_detail_split_stamps.py ./detail/finished.glb ./detail/stamped.glb
```
The Blender application is a fixture adapter, not a general importer of
arbitrary attributes, shape keys, weights or animations. It verifies the
input NPZ hashes and the original triangle/UV/normal arrays, and creates a
new receiver; original mesh is retained. UV1 is barycentrically preserved
and float32 readback matches the interpolated data exactly. The same
physical stamp samples as 0.14 are used for contrast testing.

Measured: 612→628 triangles, 320→328 vertices, 27→29 charts, one material,
zero nonmanifold edges/degenerates, unchanged surface area and volume to
numeric precision, 136448/136448 projected centres. All three embedded
textures match finished images; Trimesh reimport passes. Both screws meet
0.02 linear-light cap-to-slot contrast through mip 3 (previously through
mip 1); one at mip 4. A separate diagonal-crossing control passed; invalid
overlaps/outside footprints rejected. The base region has lower density
than the 0.14 control; there is no new full-surface paired appearance gate,
production speaker result or Unity/renderer approval. Report:
`detail-split-qualification.json (historical; see reports/history.json)`.


## Density-preserving uvunwrap packing (0.16)

`agentmesh.density_pack.pack` uses the pinned upstream `Mesh.scale` and fixed
`texels_per_unit=1` interface. Submit each authored chart as a packing-only
mesh scaled to its intended UV pixel area; preserve the real receiver and
reconstruct corner correspondence. Require all charts on one page, explicit
positive scale per chart, protected minimum singular-value texel density,
chart-wide similarity, unchanged partition, continuous non-overlap and
float32 raster validity. Pre-bake only (rotations/reflections may occur);
rebake all dependent maps. No modification or vendoring of upstream Rust.

Reproduce using the 0.15 split.npz, raw stage, and corresponding stage.blend:
```sh
PYTHONPATH=/path/to/uv-engines/wheel python tests/test_density_pack.py ./detail/raw ./detail/split.npz ./density-sweep
env -u LD_PRELOAD blender -b ./detail/stage.blend --python-exit-code 1 --python tests/test_backend_bake.py -- ./density-sweep/4-496.npz ./density-preview
python tools/finish_atlas.py ./density-preview/raw ./density-preview/finished --radius 12 --levels 5
env -u LD_PRELOAD blender -b ./density-preview/stage.blend --python-exit-code 1 --python tools/export_atlas_fixture.py -- ./density-preview
python tools/audit_atlas_export.py ./density-preview
python tests/test_detail_split_stamps.py ./density-preview/finished.glb ./density-preview/stamped.glb
python tools/compare_backend_mips.py ./paired.json ./detail/raw ./density-preview/raw
```
The fixture sweep fits 7/18 configurations. 4px/496 candidate retains
7.9px/mm on both detail charts and scales background charts 1.24x versus
0.15 (96.875% of pre-split linear density). Actual bake: 203560/203560
centres, 29 charts, 628 triangles, one material, exact UV1 and embedded maps.
Other three tested bakes each missed one centre and remain rejected.
Both screws pass mip 3; one passes mip 4. Whole-surface paired comparison
(pre-stamp) reports 12 regressions across mean, chart mean and worst-chart
mean over mips 0–5. The candidate is opt-in only; retain accepted layout.
No whole-asset renderer equivalence or actual Unity qualification. Padding
is the requested engine setting, not a certified continuous distance.
See `density-pack-qualification.json (historical; see reports/history.json)`.


## Automated feature budgets and shared detail patches (0.17)

`agentmesh.detail_plan.DetailRequest` binds a surface Stamp to explicit
feature-width/mip/sample requirements and a physical border. The analytic
`screw_slot_requirement` derives the half-response slot width from the
existing screw evaluator. Arbitrary evaluators are not inspected or guessed.
`plan()` validates each stamp and candidate shared footprint against the
explicit receiver and blockers, then greedily combines identical receiver/frame
groups where padded rectangular reservation cost decreases (or overlapping
borders require merging). Merges are bounded by `max_gap_m`. Staging cells
are deterministic temporary placements, not the final shape-aware packing.
Use `detail_split.split` and `density_pack.pack` on the result; protected
chart minimum density is mandatory. A group across unsupported surfaces,
blocked space, or incompatible frames is not automatically inferred.
Grouping is optional; no production atlas automatically replaced.

Reproduce from the verified 0.14 preferred-pack hardware stage (see above):
```
mkdir -p ./detail-plan
blender -b /path/to/0.14/stage.blend --python-exit-code 1 --python tools/extract_detail_source.py -- ./detail-plan/source.npz
python tests/test_detail_plan.py ./detail-plan/source.npz ./detail-plan/separate
python tests/test_detail_plan.py ./detail-plan/source.npz ./detail-plan/grouped --grouped
```
For each separate/grouped directory, run `tests/test_detail_split_bake.py` with the
same original stage.blend, `tools/finish_atlas.py <dir>/raw <dir>/finished --radius
12 --levels 5`, then `tools/export_atlas_fixture.py` with that directory's stage.blend,
`tools/audit_atlas_export.py <dir>` and
`tests/test_detail_plan_stamps.py <dir>/finished.glb <dir>/stamped.glb`.
Run Blender with `LD_PRELOAD` cleared as previously documented.
`tools/compare_split_mips.py report.json /path/to/0.14/raw --candidate separate
./detail-plan/separate/raw ./detail-plan/separate/split.npz --candidate grouped
./detail-plan/grouped/raw ./detail-plan/grouped/split.npz` compares unstamped
layouts at the same original texel-centre surface positions despite
different triangle subdivisions.

Actual three-screw fixture: 3->2 protected charts, 27,648->26,496 staging
reservation pixels, 636->628 triangles, both 512² one-material exports.
The shared 448/400 background scale candidate passes exact projection
coverage (174,690 grouped vs 174,467 separate); both pass all three screw
contrast checks through mip 4. Higher-density 480 and 464 candidates
failed strict projection coverage. Both 432 candidates also failed;
reserved fallback passed. At mip 4, the grouped unstamped layout improves
chart-mean albedo, roughness and metallic errors compared with separate,
but normal error increases slightly. Full 0–5 mean/worst-chart gate has
10 regressions, so this remains opt-in. 204,715 matched physical samples
were retained without exclusions. Normal errors are relative to each
layout's own mip0. This is not a production speaker rebuild, renderer
equivalence or Unity/Khronos qualification. See
`detail-plan-qualification.json (historical; see reports/history.json)`.


## Planar support preflight

`agentmesh.planar_support.inspect_support` distinguishes actual stamp support from a conservative rectangular allocation footprint. Run `python tests/test_planar_support.py`.

## Boundary-clipped detail patches

Use `detail_split` with `clip_boundary=True` and analytic support to clip allocation boundaries while preserving supported features, parent interpolation, closed topology and UV1. See `tests/test_detail_split.py`.

## Chart conditioning and packing recovery (0.20)

The pinned uvunwrap 0.3.0 topology implementation excludes triangles with
altitude <= chart-local bounding-box diagonal * 1e-6. It can also
reparameterize existing UV islands that fail its validity checks. Use
`agentmesh.chart_condition.inspect` to report thin faces before packing.
`rotate_circle_patch` rotates only the allocation frame, rejecting
noncircular/rectangular support. The source feature itself is unchanged.

`density_pack.pack(..., outline_proxies=True)` or an explicit set/list of
chart IDs enables planar packing proxies. The optional `proxy_envelope_px`
(max 0.05) is a conservative outward proxy envelope, not a runtime UV
repair. Constrained Delaunay triangulation acts only on the packing
silhouette. The original triangle UVs are restored using one fixed-scale
orthogonal similarity per chart; the original overlap, partition,
subpixel-chart and 0.2% physical triangle metric gates remain in place.
The controlled thin-triangle and hole fixture passed; the production
problem chart still failed its metric check when packed via proxy.

Run `python tests/test_packing_proxy.py` for the synthetic packing-proxy control. Fresh bakes and mip review are required before runtime use.

## Post-bake surface stamps on packed AO assets

The existing `agentmesh.stamp_glb.write` adapter supports static,
single-primitive, single-material opaque GLBs with shared ORM and AO.
The AO binding must share the exact metallic-roughness texture index,
UV set and transform with strength 1. The existing no-transform UV0,
planar receiver, unique atlas and blocker constraints still apply.

Roughness and metallic gutter updates now use separate changed-seed
masks. AO red is unchanged everywhere, including outside the charts;
editing only roughness cannot repad metallic, or vice versa. RGB(A)
image mode and opaque alpha are retained. Changed images carrying
ancillary PNG metadata are rejected rather than silently stripped.
Use the existing custom stamp evaluators, ink, artwork and relief
functions; no new geometry or UV generation is required.

### Reproduce the standalone panel control

Build the existing `examples/panel-ao-moving.json` manifest, then run
the following host Python from the toolkit root (using new output paths).
The mark is a deliberately simple authoring test, not a design proposal.

```python
import numpy as np
from agentmesh.stamp_glb import read, write
from agentmesh.surface_stamps import Stamp, ink_rectangle

src = "panel/runtime.glb"
dst = "stamped.glb"
_, _, attributes, indices, _, _ = read(src)
tri = attributes["POSITION"][indices]
n = np.cross(tri[:,1]-tri[:,0], tri[:,2]-tri[:,0])
n /= np.linalg.norm(n, axis=1)[:,None]
faces = tuple(map(int, np.where(
    (np.max(abs(tri[:,:,1]-.006), axis=1)<2e-6) & (n[:,1]>.999)
)[0]))
mark = Stamp("edge-mark", (-.05,.006,-.0425), (1,0,0), (0,0,-1),
             (.008,.0015), faces,
             ink_rectangle(.016,.003,[.7,.3,.06],roughness=.31))
print(write(src, dst, [mark], supersample=8, gutter=12))
```

Use the runtime comparator with explicit allowances for the two modified
maps, and optional independently selected chart masks:

```sh
python am.py compare-runtime panel/runtime.glb stamped.glb --allow-image albedo=RGB --allow-image metallic_roughness=G
python tests/test_stamp_orm.py
python tests/test_surface_stamps.py
```

Four new host tests exercise independent G/B padding with deliberately
nonuniform protected bytes, shared AO, RGB/RGBA, incompatible binding
rejection and metadata rejection. Existing surface stamp controls also
pass. A freshly baked moving-AO panel GLB matched its previously recorded
SHA-256. Stamping modified 312 albedo and 312 roughness pixels, with
no other channel changes. All non-image buffer payloads, indices, vertex
attributes and material definitions matched; the only JSON differences
were storage offsets/lengths. The real fixture did not touch atlas gutter
pixels; the independent synthetic gutter controls cover that branch.
The two actual GLB exports were reimported and rendered with identical
review settings. The mark was visible; the AO diagnostic images were
pixel-identical. No Unity or independent-agent qualification.
See [receipt](../reports/qualification-stamp-orm.json).

## Select a material on a multi-primitive runtime mesh

The surface-stamp GLB adapter now supports several indexed triangle
primitives and more than one material on the same untransformed static
mesh. Explicitly choose the target material index; the old single-material
default remains available. All other primitive triangles become
conservative blockers, including transparent surfaces. Additional
caller-supplied blockers are still supported. This deliberately does
not attempt through-glass or curved-surface projection.

```python
from agentmesh.stamp_glb import read, write

doc, buf, attributes, faces, images, maps = read(
    "before.glb", material_index=0)
# Inspect the selected material's flattened faces, using the returned
# attributes and indices, then create the existing Stamp definitions.
report = write("before.glb", "after.glb", stamps,
               material_index=0, supersample=8, gutter=12)
print(report["primitive_face_ranges"])
```

The read API concatenates selected primitives in document order.
Stamp.faces refers to indices in that flattened triangle list, not
the original per-primitive triangle numbers. Use the reported
primitive/first_face/face_count ranges to identify the correspondence.
All original primitive attributes, indices, materials, texture
bindings and non-target buffer-view bytes are retained. Interleaved
accessors can be read; invalid access bounds are rejected. Output
is re-decoded before publication. No new geometry is serialized.

Selected maps must be independent from other materials: shared
texture references, alternate texture indices using the same image,
shared image buffer views and overlapping target image views are
rejected, not silently cloned. The target must still use the original
opaque material requirements, embedded RGB(A) PNGs, a unique UV0
atlas, UV1, normals and tangents. All images must be embedded.
The existing AO red and channel-specific gutter protections apply.
This is not support for multi-node transformations, animation,
skinning, morph targets, arbitrary glTF extensions or texture
sharing across material domains. The report's geometry hash covers
all non-target buffer views, including untouched image payloads.

### Reproduce the tested authoring operation

```sh
python tests/test_stamp_materials.py
python am.py build examples/panel-ao-moving.json ./panel --blender /path/to/blender
python tests/test_stamp_materials.py ./panel ./multi-control
```

The second test invocation partitions the existing panel's 44 case
triangles into two selected primitives and the other 332 triangles
into a separate material with independent copies of its original maps.
It does not design a new asset. It adds the same simple planar mark
as the previous stamp control, crossing the selected primitives.
The baked baseline remains byte-identical to the earlier qualified
panel. The stamped result changes 312 albedo and 312 roughness
pixels; normal, AO, metallic, all material definitions and non-target
buffer views remain exact. Both actual GLBs imported into Blender
4.5.17 with 376 triangles and two materials and rendered with matched
settings. The mark was visible in the stamped export. Six focused
host tests passed, along with the existing surface-stamp controls.
See [receipt](../reports/qualification-stamp-materials.json).

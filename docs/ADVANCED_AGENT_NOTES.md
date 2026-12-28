# AgentMesh modelling workflow

For routine model refinement, start with [AGENT QUICKSTART](../AGENT_QUICKSTART.md).
The specialist notes below preserve earlier API guidance and qualification history.

Use this toolkit for repeatable asset construction in Blender 4.5.17 background mode.

1. Inspect real references and record physical dimensions before building a production prop. Keep dimensions in metres.
2. Construct logical named parts, with separate donor and runtime meshes. Geometry only for real physical forms; labels and printing are surface graphics.
3. Apply scale, finish hard-surface normals, and verify closed/degenerate geometry per physical shell.
4. Use the project's accepted atlas packer if available. Otherwise the unique smart-project path is a conservative fixture fallback, not a production substitute. Separate UV0 surface texture charts from UV1 non-overlapping lightmap charts.
5. Match donor/runtime part IDs; isolate pairs spatially during selected-to-active baking to avoid cross-projection. Bake tangent normals after final UV orientation, and never rotate normal-map charts without transforming samples/tangent basis.
6. Audit hit coverage, actual chart overlaps, padding and channel consistency. Review renders and per-chart mip error separately; projection success alone is insufficient.
7. Export only intended runtime objects with explicit tangent and UV attributes. Check GLB structure, official validator when available, and importer behavior. Do not export unqualified LOD candidates.
8. Keep build outputs transient; retain source, references, dependency pins, and evidence. Do not install all candidate addons globally.

The included fixture uses upstream construction functions and native Blender baking, not automatic retopology. Read README and qualification report for limitations.

## Native backends
Use `agentmesh.blender_native.solid_boolean` only on clean pre-UV solids. It returns a new object and explicit source-face provenance; keep original operands until approved. Use `lod_mesh` as a conservative candidate generator; inspect `status` and actual ratio, and reject no-op candidates. Never relax seam/part protection just to meet a target. Run `tools/audit_native.py` and the existing fixture audit. The panel test is a simplification control, not evidence of baked normal-map or mip quality.

## Procedural construction
Provision via `tools/prepare_construction.py`, with `AGENTMESH_CONSTRUCTION_SRC` pointing to the external workspace. Use `agentmesh.construction.repeat_mesh` for repeatable physical details and retain editable modifier inputs as appropriate. Use `bolt_donor` only for high-poly donors (36 radial segments qualified); `screw_runtime` is a visible head proxy, not the complete mechanical fastener. Reject invalid donors and bake details only after final UVs. Use `dual_pattern` on separate copies for topology exploration; add real thickness and validate geometry separately if needed. `enclosing_sphere` yields a conservative sphere parameter pair, not a collider mesh. Export and reconstruct node graphs using `export_node_source` and the round-trip test. Never export donor geometry or unnecessarily realize large arrays.

## Procedural surface materials
Use `agentmesh.materials.material` with physical grain scale and applied mesh scale; keep the material mapping stable across part transforms, and supply actual surface artwork via `add_surface_graphic`. Prefer `bake_channel` for connected Principled color, roughness and metallic inputs; the older `emission_override` is constant-only. Keep scalar and normal maps Non-Color and base color sRGB. Test actual texture-space microdetail at target density and in mipmaps. Never infer full atlas determinism from identical chart interiors; the Blender padding test failed full-image equality. Do not use the recipe as measured product BRDF data, and do not model printed graphics.


## Atlas finishing and mip auditing
Use `agentmesh.atlas.padding_map` with an explicit chart-ID raster and measured valid-hit mask; refuse missing interior hits. Share the same padding map across all channels. Respect per-chart reservation boundaries if provided; preserve chart interiors and neutral backgrounds. Call `paired_audit` on matching physical sample UVs from the old and new layouts, with consistent canonical ownership IDs and tangent frame. Inspect chart-weighted mean, worst chart mean, per-chart errors, and foreign/background footprint counts separately. The current helper is a host NumPy/SciPy box/bilinear clamp model; it does not repack charts or certify Unity import, compressed texture appearance, or anisotropic filtering. Preserve project-specific hierarchical packing and exact-content reuse logic. See README for API limitations.

## Atlas pipeline (0.6)
For unique, explicit UV0 charts use `agentmesh.atlas_pipeline.stage` in Blender,
`tools/finish_atlas.py` on the host, then `attach` in Blender before export. Preserve
donor/target correspondence and all geometry/normal/UV state; stage hashes do
not certify all mesh attributes. Reject charts without texel centres, missing
projection, or continuous UV overlap; do not use dilation as hole repair.
Use the exact same padding source map across all channels. Preserve UV1.
Run `tools/audit_atlas_export.py` for texture/structure checks and provision the
official compiled glTF validator separately. Never claim conformance from
Trimesh reimport alone. Do not use this unique-chart path for exact UV reuse
or repacking without a separately validated mapping.


### Part-aware UV0 (0.7)
For explicit aligned boxes and cylinders, consider `agentmesh.uvquality.seam_unwrap`
with caller-provided PART_ classification before baking; compare `quality` and
host continuous UV audit. Preserve UV1 separately. Use strict projection gate.
Do not infer compatibility from density or occupancy, waive missing hits based
on edge distance, or reuse normal-mapped charts without verified correspondence.
See README for full test. Arbitrary orientations/shapes need separate recipes.

## Content-aware atlas candidates
Use `tools/repack_atlas.py` on an existing verified stage and explicit chart families.
Never automatically adopt its candidate UV0 or textures. Prefer the accepted
layout unless paired chart-weighted mip errors (including normals) and actual
render/import validation justify the change. Keep UV1 unchanged. Exact reuse
requires identical oriented UV triangle geometry, coverage and all runtime
channel texels; do not infer from similar material or shape. Candidate files
are intentionally not compatible with `attach`. Rectangle heuristics and
nearest-chart dilation do not replace the existing project's accepted packer.


## Hierarchical packing (0.9)
Use `--mode hierarchy` for explicit family and Morton-subgroup rectangles.
Morton centres currently come from original UV bounds, not mesh-space
positions. Run `tools/sweep_atlas.py` against the same verified stage and inspect
all channel/mip regressions, including worst-chart means. No-fit is a
bounded-search result, not a proof. Do not replace an accepted atlas based on
the sweep alone. Extended padding is not restricted to family rectangles;
use reserved-only when chart reservation boundaries must be hard limits.
No UV1 edits, no post-bake rotations, and no candidate attachment without
separate validation.


## Physical locality and repacked preview attachment (0.10)
The hierarchy CLI now uses stage-local physical triangle centroids and
linearized colour/scalar/normal statistics. Use `--content-weight` to sweep
placement tradeoffs; never use similarity as a reuse proof. Exploded stage
coordinates are not assembled-space locality. Use `tools/certify_candidate.py`
to replay a schema-2 candidate, then `attach_candidate(..., preview=True)`
for a separate preview asset. Require newly staged attachment digest,
preserve UV1, verify tangent readback, and inspect paired mip and render
quality before production use. Local certificates are not signatures.
Do not overwrite accepted production atlases automatically.


## Assembled-space locality and boundary descriptors (0.11)
For exploded stages provide explicit part translations through
`assembly.part_offsets` and `stage(..., assembly_offsets=...)`; never infer
assembly from exploded coordinates. The hashed offset array is used only
for locality, not mesh identity or normal transformation. Use `--edge-weight`
to assess boundary content statistics and paired mip metrics. No candidate
may bypass exact content reuse checks. Preview attach before unexplode,
verify tangent/normal changes after restoring parts, preserve UV1, and
retain original accepted atlas if any important mip metric regresses.


## Reference-first production workflow (0.12)
Start with real reference elevations, known dimensions, measured versus
inferred landmarks and a frozen approved design. Use `reference_fit` for
planar calibration and explicit residual gates. Inspect front/rear/underside
and matched high/low views; never treat calibration or valid topology as
visual acceptance. Set feature-level density requirements with
`detail_budget` before packing. Preserve intentional separate materials
(e.g. replaceable labels, glass, emissive displays), physical openings,
pivots, and unique UV1. Reuse existing project stamp/surface-split helpers
rather than rewriting them. Keep typography as authored surface graphics,
never geometry. Retain the accepted asset when a critical gate regresses.
For production tests use the actual pinned project builders and
`PRODUCTION_REGRESSIONS.md`; distinguish historical metrics from fresh runs.

## External UV backends (0.13)
Prefer tested external engines over further custom general-purpose unwrap/packing
work. Use uvunwrap existing-chart shape packing as an opt-in pre-bake candidate;
retain deliberate seams, protected local feature density and UV1. Auto-unwrap
may change chart shapes/count. Rebake every channel after any UV changes.
Require exact triangle correspondence, continuous UV and actual projection
checks; never accept missing hits by statistical coverage. xatlas and AutoUV
are available for experiments but failed the current hardware strict bake.
Compare paired mip errors and actual matched renders before adopting production
layouts. Do not run external packers on already baked atlases. Foil and PartUV
are acquired, not qualified. Follow production reference/detail priorities.


## Preferred pre-bake packing and surface stamps (0.14)
Prefer uvunwrap existing-chart packing for authored unique charts when the
pinned engine is available. Use tools/pack_prebake.py and explicit pre-bake
application; always rebake and audit, preserve UV1. Do not replace an
approved atlas automatically or use these rotations post-bake. Use
surface_stamps for planar, bounded, explicitly selected receiver faces and
supply opaque blockers. Use caller-rasterized exact artwork and keep printed
marks texture-only. Require UV uniqueness, footprint coverage and contrast
at the intended mip; a green geometry gate cannot certify readable details.
The fresh hardware stamp qualification fails mip 2 slot contrast. Allocate
protected detail regions before rebaking; reuse the proven
surface partitioning rather than raising global resolution. No generated
models or private font files in canonical source packages.


## Detail-local allocation (0.15)
Use `detail_split.split` for explicit planar interior patches before baking.
Use feature budgets in metres and reserve actual chart core plus gutters.
Preserve source geometry and barycentric UV1; no decal planes. Rebuild and
rebake the receiver, then apply surface stamps; verify physical detail
contrast across mips. Do not blindly repack density-protected charts:
uvunwrap 0.3.0 normalizes their density when packing the full fixture.
The current workflow reserves detail cells separately from the uvunwrap
base layout. Record the resulting base density cost and retain the accepted
asset until all critical feature and whole-asset appearance gates pass.


## Density-preserving pre-bake pack (0.16)
Use `density_pack.pack` with explicit chart-scale multipliers and protected
minimum physical densities; upstream uvunwrap mesh scale is packing-only.
Reject multi-page output, changed correspondence/partition/shape, lost
feature density, or incomplete projection. Do not apply after baking.
Use exact measured feature contrast and paired whole-surface metrics, not
occupancy alone. Keep the accepted variant when any critical gate regresses.


## Automated detail requests (0.17)
Bind each stamp to explicit physical feature width, target mip and minimum
samples using `DetailRequest`. Group only compatible coplanar visible
receivers and use actual allocation savings. Plan staging cells, split,
then use the fixed-density uvunwrap packer with per-protected-chart
minimum density and rebake. Compare shared vs separate on matched physical
samples (`tools/compare_split_mips.py`), not just triangle/UV counts. Preserve the
accepted layout if any important feature or full-surface gate regresses.


## Production preflight (0.18)
Prefer a pinned actual asset build and its existing acceptance tests over
another synthetic fixture. On thin planar rings, use `planar_support`
to distinguish actual stamp support from rectangular patch containment.
A failed allocation rectangle is not proof that the physical stamp is
unsupported. Do not shrink the authored feature, silently permit clipping,
or claim successful bake from this preflight. The generalized splitter
still needs boundary-aware clipped patches and conforming adjacency.
Preserve accepted production variants pending full qualification.


## Boundary-clipped patches (0.19)
Use `detail_split` with `clip_boundary=True` and explicit analytic support
for narrow planar bands. Allocation edges may be clipped, but actual
features must remain fully supported and unobstructed. Check closed
topology, parent interpolation and independent UV1 after edge repair.
Unseeded staging charts must be resolved before bake. Reject automatic
backend chart splits unless explicitly approved and independently
revalidated. A candidate layout is not qualified until freshly baked.


## Packing conditioning (0.20)
Inspect triangle altitude before using the pinned uvunwrap backend.
Existing UVs are not a promise of strict packing-only behavior. If a
circular feature's allocation crosses a triangulation almost tangentially,
try a bounded allocation-frame rotation without moving or rotating the
feature itself. Revalidate support, topology, UV1, chart partition,
minimum density and physical triangle metrics. Packing-only outline
proxies are opt-in and must pass the same original-mesh gates. A recovered UV candidate is not a qualified runtime asset until
rebaked and stamped with verified feature contrast and whole-surface quality.

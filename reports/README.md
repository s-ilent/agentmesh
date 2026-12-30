# Qualification evidence

- `qualification.json`: compact current and retained production qualification evidence.
  Check each named run and scope; historical tests are not fresh runs.
- `history.json`: filenames, byte lengths, SHA-256 digests and selected
  scalar metadata for historical raw reports removed from the current ZIP.
  This is an index, not a full copy of the original measurements.

Full logs and detailed reports are generated in the external output folder
specified by the agent. They are not accumulated in the source distribution.

- `qualification-0.46.0.json`: standalone packed AO qualification, including the no-AO baseline, three grouping controls, direct bake and generated-image persistence. Older qualification evidence remains historical.

- `qualification-provisioning.json`: offline preparation, source inventory and functional smoke tests on the 0.45.6 base.

- `qualification-direct-toolkits.json`: fresh offline setup, direct upstream APIs and UV Toolkit negative packing control.

- `qualification-retopo-material.json`: direct CurioMesh agent API and Ucupaint masked PBR layer/bake-target fixtures.

- `qualification-ao-runner.json`: fresh standalone focused-runner execution and missing-pipeline control, plus host orchestration tests.

- `qualification-workspace.json`: fresh offline setup, workspace launcher, dependency doctor, existing AO fixture build and rendered export, and nine host controls.

- `qualification-lks-host.json`: direct CPU registry, eight methods, height HBAO and image-filter controls with many-island rejection.

- `qualification-toolkit-probe.json`: independent-process execution of eight provisioned toolkit fixtures (seven operation checks and one registration check), legacy fixture and runner controls; LKS Baker absent in this workspace.

- `qualification-coacd-cli.json`: actual native executable, planar and curved collision fixtures, sampled clearance/containment and rejection controls.

- `qualification-workspace-extension.json`: actual incremental LKS Baker setup, unchanged existing files, eight host tests and full pinned LKS CPU probe.

- `qualification-source-collection.json`: exact pinned archive collection, local Git controls, fresh offline setup, actual LKS probe and existing AO runtime regression. Live upstream fetch not exercised.

- `qualification-runtime-compare.json`: eleven host tests and preservation comparison of existing standalone panel GLBs.

- `qualification-runtime-masks.json`: scoped image-channel mask verification with existing standalone AO exports and 15 host tests.

- `qualification-solvespace.json`: original host solver, dimensioned aperture sketches and profile extrusion, with underconstrained and inconsistent controls.

- `qualification-chart-mask.json`: original chart ownership masks, five host controls and three freshly rebuilt byte-identical AO fixture GLBs.

- `qualification-stamp-orm.json`: four packed ORM stamp tests, existing stamp controls and a fresh standalone baked panel with matched runtime render review.

Specialist workflow receipts: [Material Maker](qualification-material-maker.json), [build123d](qualification-build123d.json), [xatlas](qualification-xatlas.json), [Khronos Validator](qualification-gltf-validator.json), [Tissue PATCH](qualification-tissue-patch.json), [Tissue surface lattice](qualification-tissue-lattice.json), [NodeToPython](qualification-nodetopython.json), [Trimesh sectioning](qualification-trimesh-sections.json), [NodeToPython Geometry Nodes](qualification-nodetopython-geometry.json). Historical filenames are evidence identifiers, not the current AgentMesh version.

- `qualification-stamp-materials.json`: six host controls and a freshly baked, partitioned two-material panel with matched GLB render review.

- `qualification-source-tar-pins.json`: independent review source-acquisition remediation; all original source pins and actual recompressed core setup checked.

- [uvunwrap secondary UVs](qualification-uvunwrap-lightmap.json): verified independent Rust wheel, shared compression-aligned UV1 and actual GLB audit.

- [AutoUV](qualification-autouv.json): original low-seam segmentation, merge and ARAP layout comparison on the curved CAD receiver.

- [CurioMesh organic retopology and normal bake](qualification-curiomesh-organic.json): public Spot model, rejected native UV layout, successful composed uvunwrap layout and GLB audit.

- [CurioMesh Turbo and local refinement](qualification-curiomesh-turbo.json): matching official native library, CPU execution, guarded selected-face relaxation and exact undo/redo.

- [Multiresolution reconstruction](qualification-multires-reconstruction.json): original Blender projection and reshape on the organic quad result, saved editable detail levels and high-level export.

- [Skinned subdivision](qualification-skinned-refinement.json): RobotExpressive, shape reconstruction, normalized weight transfer, real pose sampling and GLB skin/morph/animation checks.

- [Different-topology transfer](qualification-topology-transfer.json): actual head and hand collapse candidates, original morphs and weights, sampled poses and normalized four-influence GLB.

- [Robust weight inpainting](qualification-robust-weights.json): official native runtime, derived variable-clearance hand shell, nearest/inpaint/smoothing comparison and normalized live GLB export/reimport.

- [OmooNodes helical component](qualification-omoo-spring.json): original repeat-zone asset, edited pitch/turn count, closed mesh, actual render and evaluated GLB reimport.

- [Section-derived planar flange](qualification-profile-flange.json): existing Shapely profiles, round/slotted cutouts, rejected minimum web, constrained cap coverage and DXF/GLB reimport.

- [Hollow CAD sweeps and lofts](qualification-build123d-duct.json): fresh isolated build123d runtime, annular sweep, ruled hole-aware loft, STEP and independent GLB checks.

- [Smooth loft and spatial sweep](qualification-build123d-spatial.json): original non-ruled elliptical loft and Frenet-oriented helix sweep, sampled section/slope checks, STEP and actual GLB audit.

- `qualification-curved-bakes.json`: reproduced curved/CAD coverage failures, measured corrections, confirmed and outstanding export checks.

- `qualification-source-crlf.json`: diagnosis of the live Simple Collider source failure by exact Git tree reconstruction and historical tar reproduction.

- `qualification-readability-pass.json`: exact AST equivalence and focused host checks for eleven reformatted authoring modules; clean-checkout acquisition confirmation.

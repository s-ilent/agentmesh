# AGENT QUICKSTART — use the modelling toolkit

AgentMesh collects modelling, mesh processing, UV, material, baking and review tools. Start with [capability status](docs/CAPABILITY_STATUS.md) and [model authoring](docs/MODEL_AUTHORING.md). Use upstream APIs directly where appropriate. For new assets, compose operations or use a manifest; for existing assets, retain their source and pipeline.

## 1. Prepare and inspect

Optional [Plant Lab and Fitting Lab](specialists/README.md) reuse the existing botanical and garment-fitting toolkits. Use `am.py plant`, `am.py garment-field`, `am.py garment-fit` and `am.py specialists setup`. The optional [architecture/BIM specialist](specialists/bim/README.md) uses `am.py bim` to build and validate shared-boundary IFC foundations and native Blender scenes. No additional dependencies are needed for ordinary AgentMesh modelling.

For access to the original addon operators and library modules, see [direct toolkit access](docs/TOOLKITS.md). Do not reimplement an upstream operation merely because the convenience adapters expose a narrower API.

Use the [offline setup command](docs/SETUP.md) for the upstream pipeline, construction addons and native backends. `am.py sources list` exposes the pinned upstream inventory. `am.py doctor --require BACKEND` fails when a requested backend's explicit files are absent; run the appropriate functional test after provisioning.

Unpack AgentMesh into a source directory. Use Blender 4.5 LTS (tested 4.5.17)
and a separate host Python environment. In a shell:

```sh
export AGENTMESH_SRC=/absolute/path/to/AgentMesh
export BLENDER=/absolute/path/to/blender
python -m pip install -r "$AGENTMESH_SRC/config/requirements-host.txt"
python "$AGENTMESH_SRC/am.py" doctor --blender "$BLENDER"
```

The doctor distinguishes optional backends from core requirements. If the original production generator is standalone, use its documented Blender-only build first; do not introduce toolkit dependencies simply to exercise them. If a network-disabled environment cannot clone, recover the pinned generator and its exact inputs via authorized repository/file access, verify their Git blob hashes, and restore the project-pinned Blender binary from the shared tool archive. Do not substitute assets or stop merely because a full checkout is unavailable. Do not
install every optional backend for a bevel. Keep the original generator and
its inputs; run its original build command into a fresh local output folder.
The root `asset_blender.py` is a compatibility launcher for existing
production callers; its single implementation is `tools/asset_blender.py`.
Do not change a generator's path solely to follow toolkit file organization.
If Blender cannot import sibling asset modules, use a local launcher with
`--python-use-system-env` and a narrowly scoped `PYTHONPATH` containing the
asset's own source directory (not host Python's incompatible binary packages).

For standalone production generators, distinguish geometry/bake dependencies from room-placement-only dependencies. If a module imports a room helper at module load but uses it only in its placement function, defer that import into the function rather than inventing a placeholder or copying an entire unrelated room pipeline. Keep the placement signature unchanged.

A transparent/untextured part may be deliberately outside the baked atlas. If a missing specular band occurs there, compare the actual donor profile stations and receiver silhouette before changing atlas resolution; preserve necessary physical geometry rather than forcing a texture. For an isolated change, compare all unaffected source parts and the exported attribute/index and embedded-image payloads in both poses (not just whole-file hashes).

Before using saved review scenes, check that generated/edited texture pixels survive reopening. Blender's pack-all step can omit unsaved generated image pixels. For a generated image filled through `pixels.foreach_set`, call `image.update(); image.pack()` explicitly and reopen the saved scene to inspect the actual pixels/materials. A black or wrong-colored donor is a dependency failure, not evidence of a receiver defect.

For an editable `.blend`, open a copy instead. For an AgentMesh JSON manifest,
`am.py build MANIFEST OUT --blender "$BLENDER" --model-only` builds editable
HIGH/LOW assemblies; omit `--model-only` for the full bake. This is not a
universal `.blend` rebaker.

Inspect matched before renders of the runtime model (and donor, if available).
Choose one visible defect: wrong proportion, missing physical detail, sharp
transition, distorted highlight, seam, or projection/texture defect. Record
which part is responsible and its physical dimensions. Ordinary reference
views suffice; camera fitting is deferred, not a prerequisite.

For anatomical fitting, skin weights, morphs and clothing correctives, start with [Fitting Lab](specialists/fitting/README.md). For clothing where nearest-surface weights are unreliable, use [Robust Weight Transfer](docs/ROBUST_WEIGHTS.md) with explicit surface matching, inpainting, and pose validation. For transferring relative shapes and skin weights to aligned, different mesh topology, see [attribute transfer](docs/TOPOLOGY_TRANSFER.md). For subdividing rigged meshes without discarding relative expression targets, see [skinned refinement](docs/SKINNED_REFINEMENT.md). For recovering a donor surface on a retained editable quad cage, use [Blender multiresolution reconstruction](docs/MULTIRES.md). For accelerated organic retopology and guarded local cleanup, use [CurioMesh Turbo](docs/CURIOMESH_TURBO.md). For organic static receivers, use [CurioMesh and uvunwrap](docs/CURIOMESH_ORGANIC.md) to retain editable quads and bake an independently audited runtime copy. For turning nested Blender procedural shader or geometry groups into reusable Python recipes, use [NodeToPython](docs/NODETOPYTHON.md). The geometry example reconstructs an editable component-array modifier and exports the evaluated result. For editable repeated motifs on subdivided curved quad surfaces, use [Tissue PATCH tessellation](docs/TISSUE.md) and its original refresh operator. To reshape an existing patterned mesh without changing its rest topology, use the [Tissue surface lattice workflow](docs/TISSUE.md#non-destructive-surface-lattice-deformation). For standalone UV authoring and shared exact-size packing of pre-bake meshes, use [xatlas Python](docs/XATLAS_PYTHON.md). For low-distortion texture islands where fewer seams are more important than packing efficiency, compare the original [AutoUV](docs/AUTOUV.md) layouts. To add independent compression-aligned UV1 to already textured static meshes without replacing UV0, use [uvunwrap](docs/UVUNWRAP.md). For procedural material graphs, use [Material Maker](docs/MATERIAL_MAKER.md): install the pinned Godot runtime, edit a copy of the upstream .ptex, and export actual PBR maps. For the qualified CAD surface filling and material transfer workflow see [build123d](docs/BUILD123D.md). To derive measured cross-section DXFs or split a closed pre-UV solid with capped cut faces, use the [direct trimesh workflow](docs/TRIMESH.md).

## 2. Select geometry explicitly

Run a short Python script inside Blender, not host Python:

```sh
"$BLENDER" /path/to/source.blend -b --python-exit-code 1 -P edit.py
```

At the start of `edit.py`:

```python
import os, sys, bpy, json
sys.path.insert(0, os.environ['AGENTMESH_SRC'])
from agentmesh.core import diagnostics
bpy.context.view_layer.update()
for obj in bpy.context.scene.objects:
    if obj.type == 'MESH':
        print(obj.name, diagnostics(obj))
o = bpy.data.objects['EXACT inspected part name']
# After selecting in Edit Mode, return to Object Mode before reading selection.
face_ids = [p.index for p in o.data.polygons if p.select]
edge_keys = [tuple(e.vertices) for e in o.data.edges if e.select]
# Or inspect the actual local-space geometry in a generated scene:
for p in o.data.polygons:
    print(p.index, tuple(p.center), tuple(p.normal), p.area)
```

Face IDs and vertex pairs refer to the **current** mesh, not a prior build.
`edge_keys` are pairs of vertex indices, not edge indices. Inspect/select only
the intended feature. Geometry-changing tools may renumber IDs. Use metres,
positive applied unit scale where required, and update the view layer before
reading transforms. Do not use world-space coordinates as local coordinates.

## 3. Choose the smallest existing operation or generator parameter

First check whether the original generator already has the necessary
dimension or resolution parameter. Change that locally instead of forcing a
geometry operation. Compare a small source patch with the original scene;
combine accepted local edits and rerun the original bake, since atlas packing
can change even for unrelated parts. All calls below are Blender APIs unless
labelled host. Typical refinement
calls return `(candidate, report)`; the candidate is a separate object and
the source is unchanged. Inspect both; remove/hide the overlapping source
only in the local test scene. When integrating into a generator, replace its
part-list entry and preserve required names, collections, transforms and pivots.

| Defect / task | Use | Input and constraints |
|---|---|---|
| Sharp manufactured edge | `mesh_edit.bevel_edges(o, edge_keys, width_m=.002, segments=2, max_error_m=.002)` | Same width; closed static pre-UV solid, one material at most. |
| Different edge widths or protected vertices | `refine.bevel_widths` | Vertex pairs with width per edge; pre-UV solid. [Example](docs/LOCAL_REFINEMENT.md#3-apply-distinct-edge-bevel-offsets). |
| Flat face has distorted shading | `refine.flatten_normals(o, face_ids)` | Explicit planar faces; retains topology/UVs; inspect tangent changes. |
| Misaligned panel plane | `refine.align_planes` | Face IDs, world target planes, pins, movement/strain limits. [Example](docs/LOCAL_REFINEMENT.md#2-re-align-selected-panel-surfaces). |
| Existing rounded transition uneven | `rounded_refine.trace_quad_strip` then `refine_strip` | Connected rectangular quads + ordered first row; world support normals. [Example](docs/ROUNDED_REFINEMENT.md). |
| Missing recessed seat or lip | `recess_detail.face_frame` then `recess_face` | One convex planar n-gon on closed solid, local 2D mouth/stages, backing/ligament limits. [Example](docs/RECESSED_DETAILS.md). |
| Missing continuous groove or molded ridge | `belt_detail.trace_belt` then `seam_profile` / `refine_belt` | Complete closed prismatic quad belt with matching rails. [Example](docs/BELT_DETAIL.md). |
| Duplicate vertices / degenerate mesh | `mesh_edit.repair(o)` | Explicit pre-UV part; hole filling opt-in. |
| Need different topology | `mesh_edit.remesh` | Closed pre-UV part, sampled distance budget; candidate only. [Guide](docs/SURFACE_EDITING.md). |
| Missing physical silhouette feature | Reuse actual donor part dimensions and the original builder; `primitives` when needed | Do not bake away visible silhouette or openings; do not reconstruct a good part. |
| Projection, chart or texture defect | Reuse existing production atlas and bake APIs | [UV/bake guide](docs/ADVANCED_WORKFLOWS.md); `materials.bake_channel` for connected material inputs. |

Example: one selected edge group on a suitable pre-UV source part:

```python
from agentmesh.mesh_edit import bevel_edges
assert edge_keys, 'Select the intended edges first'
q, report = bevel_edges(o, edge_keys, width_m=.002, segments=2,
                        max_error_m=.002)
print(json.dumps(report, indent=2))
o.hide_set(True); o.hide_render = True
bpy.ops.wm.save_as_mainfile(filepath='/absolute/local/review.blend')
```

The example widths are not universal product dimensions. Use the actual
reference and the original part's clearance/budget. Keep the source file.

## 4. Resolve errors at their source

- **Pre-UV requirement:** topology edits cannot silently preserve a finished
  atlas, custom normals, groups or material boundaries. Return to the editable
  construction part; use a suitable normal-only correction if that is the defect.
  Never delete attributes from the accepted runtime to make a test pass.
- **Invalid selection:** update geometry IDs; choose nonplanar manifold edges,
  the supported planar face, strip or belt topology. Use the linked guide for
  the exact frame and constraints. Do not force arbitrary geometry into a tool.
- **Movement, overlap or distance failure:** inspect the candidate's intended
  physical change; revise selection/offset/segments. Do not relax a gate simply
  to make the operation succeed. A rejected candidate is not a deliverable.
- **Projection failure:** inspect donor/receiver correspondence, cage and
  material/part boundaries. Preserve the project's established bake gates.
  Trace failed texel centres to their receiver faces; check normal-directed
  donor hits before increasing ray distance. Mismatched boolean cutter
  profiles may require only a local generator parameter correction. Preserve
  source artwork projection UVs separately from the runtime atlas.

## 5. Rebuild only affected outputs, then verify

Prefer the original generator's bake/export workflow over custom glue. Work
before UV generation when changing topology; regenerate affected UV0 and UV1
and all affected bakes. A geometry/normal correction may change the tangent
basis even when UV coordinates stay unchanged. Preserve intentional material
separation, chart density, padding and swappable/animated parts.

Check geometry diagnostics, UV overlaps/out-of-range/degeneracy, measured bake
coverage and interior misses, channel appearance, export counts and UV/tangent
attributes. For multi-material assets, distinguish the UV sets actually
used by each textured material from intentional dummy UV0 coordinates on
untextured parts. Audit every textured atlas domain and the complete lightmap
UV set; never silently exempt an actually sampled UV set. When a production
bake has known misses, record baseline and candidate separately, attribute
misses to parts when the pipeline supplies labels, and keep the original gate.
A successful export does not establish a clean bake. `agentmesh.host.uv_audit` and `glb_structure` run in host Python. For an existing generator that writes UV triangles as a mapping from part name to lists of 3×2 triangle coordinates, audit a shared atlas together, not each part independently:

```python
import json, os, sys
from pathlib import Path
sys.path.insert(0, os.environ['AGENTMESH_SRC'])
from agentmesh.host import uv_audit, glb_structure
uv = json.loads(Path('output/uv.json').read_text())
print(uv_audit([tri for part in uv.values() for tri in part]))
print(glb_structure('output/asset.glb'))
```

Adapt the input paths and shape to the actual generator; audit separate atlas domains separately. `glb_structure` lists exported attributes, not a lightmap UV quality test. For material-only refinements check that geometry and UVs stay identical, then compare pixels in unaffected atlas regions. Keep the original generator's projection validator. A higher coverage percentage can hide a loss of sampled surface: report occupied area/sample count as well as interior misses. If a Blender UV pack appears to do nothing, explicitly select UV loops in Edit Mode (not only mesh faces) before packing, then verify the resulting atlas bounds and density. Compare actual runtime highlights against the donor before increasing geometry or atlas size. A higher map resolution is a cost trade-off, not an automatic improvement.
Compare **runtime** before/after Blender renders at identical camera, lights,
exposure and resolution; include a close-up of the defect. Use the original
review script. `tools/review_asset.py` is for AgentMesh build folders, not an
arbitrary `.blend` reviewer. If the original review is too wide, reuse its reimported runtime scene and change only camera target/framing/resolution for a paired detail view; do not replace materials or relight just one revision. Structural checks are not visual approval.

Save the source patch,
reproduction command, small receipt and before/after evidence locally. Do not
commit experimental production changes or bundle generated assets with the
source toolkit. `am.py qualify` is a separate toolkit regression suite, not a
substitute for the actual asset bake.


## Packed geometric AO and saved review images

See [Packed AO](docs/PACKED_AO.md) for the existing atlas pipeline's opt-in
AO stage. Use explicit rigid groups, physical ray distance, and original
projection settings; isolate independently moving parts. AO belongs in ORM
red, not albedo. Existing generators can call the direct grouped bake API
and the host channel-safe merge/audit helpers without adopting the manifest
builder. Repack UVs before baking AO; post-bake chart reuse rejects AO stages.

For generated image pixels changed in Blender, call
`agentmesh.occlusion.persist_generated_image(image)` and reopen the review
scene to check the image before evaluating the model. Ensure a real user or
fake user keeps the packed image alive.

For a complete focused packed-AO regression, run `python am.py qualify ./qualification-ao --suite ao --blender /path/to/blender` after provisioning the pipeline. Use a fresh output directory. Inspect qualification.json and per-step logs; this suite includes the rendered exported fixture, not just a successful import.

For agents starting separate processes, use `python am.py --workspace /path/to/workspace COMMAND ...` instead of sourcing env.sh each time. Custom Blender generators can run with `python am.py --workspace /path/to/workspace exec /path/to/blender -b --python-exit-code 1 -P generator.py`. See [workspace setup](docs/SETUP.md#run-directly-from-a-provisioned-workspace).

Before choosing an upstream addon for a task, run `python am.py --workspace ./workspace probe OUT --blender /path/to/blender --toolkit NAME` if you need a fresh operation check. `doctor` checks source presence, not successful operations. Read the scope in `probe.json`; registration, skipped backends and rejected operations are not blanket qualification.

If a needed optional toolkit is absent, use `python am.py extend acquisition.zip ./workspace NAME` rather than provisioning everything again. Probe the added toolkit separately; extension only installs verified source.

For full default qualification, install `config/requirements-qualification.txt` rather than only the base host requirements. The flat bake path does not require upstream setup.

If no acquisition ZIP is available, use `python am.py sources collect acquisition.zip --cache ./source-cache --fetch` to attempt exact locked Git exports, or collect offline from individually verified snapshots. Keep the cache for retries; never change the pins to bypass a digest mismatch. See [source collection](docs/SETUP.md#collect-an-acquisition-zip-from-pinned-sources).

For a material-only edit of a static GLB, use `python am.py compare-runtime BEFORE AFTER --report comparison.json` with only the required `--allow-image NAME=CHANNELS` or `--allow-ao` exception. It checks actual accessor payloads and resolved material/texture bindings. See [runtime preservation](docs/RUNTIME_COMPARE.md); retain original bake validation and matched render review.

For a local material repair, further restrict the allowed channels with `--mask-image NAME=approved-region.png`. Use the preselected edit region or original chart ownership, including intended padding, not a mask derived from the candidate's differences. See [local pixel preservation](docs/RUNTIME_COMPARE.md#restrict-a-local-edit-to-selected-pixels).

Use `python am.py chart-mask ORIGINAL_BUILD` to inspect original chart ownership, then `python am.py chart-mask ORIGINAL_BUILD approved.png --part NAME` (or `--chart ID`) to generate a protected-region mask for the runtime comparator. See [automatic chart masks](docs/RUNTIME_COMPARE.md#generate-an-approved-mask-directly-from-the-original-atlas). Legacy builds require an explicit original padding policy.

For planar printed or shallow baked surface details on an existing compatible static GLB, use `agentmesh.stamp_glb.write` with the original surface stamp APIs. Packed shared AO is now preserved, and roughness/metallic padding is channel-specific. See [post-bake stamping](docs/ADVANCED_WORKFLOWS.md#post-bake-surface-stamps-on-packed-ao-assets). Use original receiver faces and clearances; validate the candidate and review its actual export.

For a finished GLB, run the original [Khronos glTF Validator](docs/GLTF_VALIDATOR.md) in addition to structural, UV, bake and visual checks. Use `am.py --workspace workspace gltf-validator validate asset.glb --report asset-validation.json`; inspect the warning messages and use `--warnings-as-errors` when a strict release gate is appropriate. Do not suppress warnings just to pass.

For multi-primitive static assets with independent material maps, pass `material_index=N` to both `agentmesh.stamp_glb.read` and `write`. Use selected-material flattened face IDs. Other material geometry automatically blocks stamping; shared texture domains are rejected. See [material-local stamps](docs/ADVANCED_WORKFLOWS.md#select-a-material-on-a-multi-primitive-runtime-mesh).

For editable helical components such as coil springs, use the original [OmooNodes O Screw asset](docs/OMOO_NODES.md) with a native curve sweep. Keep the parameterized source and validate the evaluated result before baking.

For a flange, gasket or mounting plate derived from an existing CAD section, use [the measured planar profile example](docs/PLANAR_PROFILES.md) and the existing Shapely profile APIs. Preserve the measured outline, check webs and holes, and reimport the actual cut pattern and solid.

For hollow bent tubes and tapered transitions, use the [original build123d sweep and loft example](docs/BUILD123D_DUCT.md). Preserve the bore with annular sections, validate section areas after STEP reimport and audit the tessellated output separately.

For smooth noncircular lofts and spatial sweeps, use the [original build123d multisection and frame example](docs/BUILD123D_SPATIAL.md). Select orientation based on the actual curve; verify the intermediate sections rather than assuming a smooth or untwisted result.

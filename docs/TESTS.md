# Test inventory and execution scope

`tests/test_*.py` files are not a flat pytest suite: many are Blender scripts,
child processes, or stages requiring inputs from a previous build. Run the
selected suite via `am.py qualify` ([CI instructions](CI.md)). Consult
`tools/qualify_agentmesh.py` for the authoritative executable lists and
arguments.

At the reviewed checkout there were 110 scripts: 62 named directly in the
qualification runner, five additional Blender child scripts reached by bridge
tests, and 43 other standalone, optional or staged scripts. The new catalogue
test is also in the host list (111 total / 63 directly named after this change).
A script being listed does not establish a passing run or that it is safe to
execute without its input dependencies.

| Selected suite | Execution |
|---|---|
| Default host | `HOST` list: host Python; full qualification requirements |
| Default with Blender | `BLENDER` list and explicit bridge calls, plus host tests |
| `--bake` | Six full fixtures, scratch CAD generation, projection-miss and surface-mask controls |
| `--native` | Adds optional native surface-edit check |
| `--suite ao` | Focused provisioned-pipeline AO plan, direct grouped-AO test and matched review |

## Scripts not directly named in the qualifier

All remaining test scripts are classified below by their actual entry-point
requirements, not by whether a filename contains "Blender". They are retained
for reuse. The staged and optional groups are not newly qualified; some
historical fixtures may require regeneration from their documented inputs.

### Run through a bridge (already exercised by default Blender qualification)

Use the corresponding `_bridge.py` runner, not these child scripts directly.

`test_components_blender.py`, `test_corrective_blender.py`, `test_modules_blender.py`, `test_nonrigid_blender.py`, `test_pose_fit_blender.py`.

### Additional standalone host controls

Run host scripts individually. `repack` accepts an optional existing stage and `--report PATH`; `hierarchy` requires `--report PATH`. `surface_stamps` optionally accepts a prior hardware GLB and output path. No fresh complete run is implied by their presence.

`test_assembly_locality.py`, `test_locality.py`, `test_packing_proxy.py`, `test_planar_support.py`, `test_reference_detail_budget.py`, `test_stamp_support.py`, `test_surface_stamps.py`, `test_repack.py`, `test_hierarchy.py`.

### Optional upstream/native operations

Provision the specific backend; see [toolkit catalogue](TOOLKITS.md) and the linked test guides. `probe` runs selected addon/CPU controls; native tests require compiled backends. These are not default qualification.

`test_coacd_cli.py`, `test_construction.py`, `test_curiomesh_agent.py`, `test_direct_toolkits.py`, `test_lks_baker_host.py`, `test_native.py`, `test_solvespace_host.py`, `test_ucupaint_material.py`.

### Material and atlas stages

Generate swatches with Blender `test_materials.py`; `test_atlas.py` consumes the swatches folder and a report path. The pipeline Blender script produces raw/ and stage.blend; the host script consumes the resulting folder.

`test_materials.py`, `test_atlas.py`, `test_atlas_pipeline.py`, `test_atlas_pipeline_host.py`.

### Assembled hardware and UV stages

Require the matching synthetic hardware scene, candidate data or prior raw/finished stage. Follow [advanced workflows](ADVANCED_WORKFLOWS.md) in order; host prepare/audit and Blender attach are distinct steps.

`test_assembled_hardware_bake.py`, `test_assembled_hardware_host.py`, `test_assembled_hardware_attach.py`, `test_backend_bake.py`, `test_preferred_pack.py`, `test_uvquality.py`, `test_uvquality_bake.py`, `test_uvquality_host.py`.

### Detail allocation and repack stages

Depend on earlier preferred-pack/detail or raw stage inputs, with explicit candidate and output paths. Use the exact matching staged fixture; don't pass arbitrary assets. See [advanced workflows](ADVANCED_WORKFLOWS.md).

`test_density_pack.py`, `test_detail_plan.py`, `test_detail_plan_stamps.py`, `test_detail_split.py`, `test_detail_split_bake.py`, `test_detail_split_stamps.py`, `test_repacked_bake.py`, `test_repacked_host.py`, `test_repacked_attach.py`.

### Other staged Blender integrations

Require generated node archive, recovered geometry, calibrated camera inputs, seam/texture assets or trim inputs. See [advanced workflows](ADVANCED_WORKFLOWS.md), [local refinement](LOCAL_REFINEMENT.md), [reference surface](REFERENCE_SURFACE.md), and [topology/texture](TOPOLOGY_FILLET_TEXTURE.md).

`test_node_roundtrip.py`, `test_recovered_parent_blender.py`, `test_reference_camera.py`, `test_topology_texture_blender.py`, `test_trim_export.py`.

Before adding any of these to routine CI, reproduce its actual prerequisites and confirm it runs on a clean checkout. Do not mark unexecuted historical scripts as obsolete solely because they are outside the default suite.

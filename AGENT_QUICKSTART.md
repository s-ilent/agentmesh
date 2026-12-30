# Agent quickstart

AgentMesh composes existing modelling, UV, bake and review tools. Choose an
operation by task in the [command catalogue](docs/COMMANDS.md). For existing
assets, retain their original generator and pipeline rather than adopting a
new manifest just to refine one part.

## 1. Prepare and inspect

Use Python 3.13 in an isolated host environment and Blender 4.5.17 LTS.

```sh
python -m pip install -r config/requirements-host.txt
python am.py doctor --blender /path/to/blender
python am.py --help
python am.py build examples/panel-module.json ./panel --blender /path/to/blender
```

This built-in bake needs no upstream workspace. For editable HIGH/LOW
construction only, add `--model-only`. For other manifests, check their
requirements (for CAD, install CadQuery). Use fresh output folders.

Install only the upstream backend needed for your task. See [setup](docs/SETUP.md)
and [toolkits](docs/TOOLKITS.md). An optional source workspace can be collected
with `python am.py sources collect acquisition.zip --fetch` and provisioned with
`python am.py setup acquisition.zip ./workspace`. Live core acquisition and fresh workspace provisioning passed in [CI](https://github.com/s-ilent/agentmesh/actions/runs/52749037741). Use a verified original snapshot if offline, never bypass the pin. Run commands with
`python am.py --workspace ./workspace COMMAND ...`. Use `extend` to add
sources and `probe` for operation-specific verification; doctor checks
presence only.

## 2. Select geometry explicitly

For an existing .blend, open a copy in Blender. Run a Python script through
`blender -b source.blend --python-exit-code 1 -P edit.py`. Put the toolkit
checkout on the script's import path:

```python
import sys, bpy
sys.path.insert(0, "/absolute/path/to/agentmesh")
from agentmesh.core import diagnostics

bpy.context.view_layer.update()
for obj in bpy.context.scene.objects:
    if obj.type == "MESH":
        print(obj.name, diagnostics(obj))
```

Inspect the actual part, local coordinates, dimensions, selection and
topology. Face IDs and vertex-index pairs refer to the current mesh.
Use metres; don't reuse indices from an earlier revision.

## 3. Choose the smallest existing operation or generator parameter

| Task | Start here |
|---|---|
| Construct an asset, CAD solid, profile or repeated component | [Model authoring](docs/MODEL_AUTHORING.md) and [commands](docs/COMMANDS.md#build-and-surface-authoring) |
| Repair bevels, normals, planar alignment, grooves or recesses | [Local refinement](docs/LOCAL_REFINEMENT.md), [detailed selection guide](docs/AGENT_REFERENCE.md#3-choose-the-smallest-existing-operation-or-generator-parameter) |
| Organic retopology and layered materials | [CurioMesh and Ucupaint](docs/RETOPO_MATERIAL.md) |
| Fit clothes, transfer weights or preserve expressions | [Fitting Lab](specialists/fitting/README.md) |
| Author plants or buildings | [Specialists](specialists/README.md) |
| UV, projection and atlas repair | [Advanced workflows](docs/ADVANCED_WORKFLOWS.md) and [packed AO](docs/PACKED_AO.md) |
| Local decal or PBR edit on compatible static GLB | [Surface stamps](docs/ADVANCED_WORKFLOWS.md#post-bake-surface-stamps-on-packed-ao-assets) and [runtime comparison](docs/RUNTIME_COMPARE.md) |

Prefer the original generator parameter or upstream operator over a
bespoke geometry algorithm. Never remove existing UVs, normals, skin
weights or material assignments to force a tool to accept the mesh.
Keep physical silhouette features as geometry and printing as surface
graphics. Respect the operation's documented preconditions.

## 4. Resolve errors at their source

For topology edits, return to the editable pre-UV part and rebake affected
maps. For projection misses, inspect receiver/donor correspondence,
isolation, raster coverage and cage settings; never weaken the coverage
gate to obtain an export. Keep independent moving parts isolated for AO.
If an operation rejects a candidate, revise the selection or parameters
rather than hiding the failure.

## 5. Rebuild only affected outputs, then verify

Preserve part IDs, transforms, pivots, material boundaries and the original
runtime build. Check geometry, UV0/UV1, actual bake coverage and material
channels. For material-only edits on static GLBs, use
`am.py compare-runtime BEFORE AFTER` with only the intended image-channel
exceptions. Use `chart-mask` from the original bake to restrict local
edits. Compare the actual runtime export's matched before/after renders;
structural validation is not visual or Unity approval. Save source changes,
reproduction steps and compact evidence, not temporary generated assets.

For a toolkit regression rather than asset approval:

```sh
python -m pip install -r config/requirements-qualification.txt
python am.py qualify ./qualification --blender /path/to/blender --bake --timeout 600
```

See [CI](docs/CI.md), [test inventory](docs/TESTS.md), and [detailed agent
reference](docs/AGENT_REFERENCE.md) for staged workflows, selection examples,
and troubleshooting. Read only the guide relevant to your task.

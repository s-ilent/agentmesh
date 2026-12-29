# CurioMesh and Ucupaint

Use the original toolkit APIs instead of implementing equivalent operations in AgentMesh. Both pinned GitHub source snapshots declare Blender 4.2 or later and were executed in background Blender 4.5.17 LTS.

## Prepare

```sh
python am.py setup acquisition.zip ./workspace --extra-toolkit CurioMesh --extra-toolkit ucupaint
source ./workspace/env.sh
python am.py doctor --require CurioMesh --require ucupaint
```

The snapshots are hash-verified by the existing source setup. The default setup remains lightweight; both addons are optional. Use fresh background Blender processes, isolated Blender user resources and trusted inputs. No upstream source edits or global preferences are required.

In Blender scripts:

```python
import os, sys
sys.path.insert(0, os.environ["AGENTMESH_SRC"])
from agentmesh.toolkits import enable
```

## CurioMesh 1.0.1

Enable the GitHub addon, not the extensions-only version. The original `agentcmd` interface exposes commands, JSON argument schemas, structured errors, history and result measurements. Discover commands at runtime rather than duplicating their schemas.

```python
enable("CurioMesh")
from CurioMesh import agentcmd

def call(name, args=None):
    reply = agentcmd.run(name, args)
    if not reply["ok"]:
        raise RuntimeError(reply)
    return reply["result"]

commands = call("commands.list")
# Select the intended source mesh in Object Mode before running:
call("auto.start", {"use": "GAME", "detail": 6})
state = call("job.wait", {"seconds": 60})
if state["running"] or not state["has_result"]:
    raise RuntimeError("Retopology has not finished")
numbers = call("result.numbers")
# Inspect metrics and the candidate before applying.
# For a separate editable mesh with no bake:
call("apply", {"mode": "NEW", "bake": "OFF", "uvs": False})
```

The pinned version's schema accepts NEW and REPLACE, not NEW_OBJECT (the older documentation example is stale). Detail is a use-dependent parameter, not a target polygon count. Choose it by desired result and assess actual shape loss. An aggressive detail=30 trial reduced a 960-triangle sphere to 75 quads but changed 28.39% of the view; that candidate was not accepted. The qualified synthetic control uses a 3,968-triangle sphere and detail=6, producing 256 nondegenerate quads, zero nonmanifold edges and 3.05% upstream camera change. Original source positions and polygon count are unchanged.

All 104 upstream commands are discoverable. The initial smoke-test sequence and a separate [organic retopology and normal-bake workflow](CURIOMESH_ORGANIC.md) are execution-qualified. The latter uses uvunwrap because the original automatic bake UVs failed the export audit. [Native CPU acceleration and guarded local Source Relax](CURIOMESH_TURBO.md) are separately qualified. Complex scans and hard-surface parts, remaining Tidy/Auto Fix operations, GPU and LODs remain unqualified. The source archive contains Rust source, not a compiled core; the fixture works without it. Install the matching official binary with the optional native installer.

See the upstream snapshot's docs/AGENTS.md for its original command-file runner, mailbox and optional MCP tooling. AgentMesh does not duplicate these protocols.

## Ucupaint 3.0.2

Enable the original addon and use its operators on the selected mesh and editable material. The active material must use nodes and the object must have UVs. For multiple image inputs, use filenames with recognizable channel names; inspect the created channels rather than assuming autodetection succeeded.

```python
import bpy
enable("ucupaint")
bpy.ops.wm.y_quick_ypaint_node_setup(type="BSDF_PRINCIPLED")
mat = bpy.context.object.active_material
group = next(n for n in mat.node_tree.nodes
             if n.type == "GROUP" and n.node_tree.yp.is_ypaint_node)
yp = group.node_tree.yp
bpy.ops.wm.y_open_images_as_single_layer(
    files=[{"name": "base_color.png"}, {"name": "metallic.png"},
           {"name": "roughness.png"}, {"name": "bump.png"}],
    directory="/absolute/path/to/textures/",
    uv_map="UVMap", add_mask=True,
    mask_uv_name="UVMap", mask_color="WHITE")
```

Layer edits and masks remain in the original editable node tree. For headless texture output use the current bake-target interface:

```python
settings = yp.bake_target_global_settings
settings.use_custom_resolution = True
settings.width = settings.height = 1024
settings.samples = 4
settings.fxaa = False
settings.bake_device = "CPU"
settings.uv_map = "UVMap"

area = next(a for a in bpy.context.window.screen.areas if a.type == "VIEW_3D")
region = next(r for r in area.regions if r.type == "WINDOW")
with bpy.context.temp_override(area=area, region=region):
    assert bpy.ops.wm.y_bake_all_targets() == {"FINISHED"}

for target in yp.bake_targets:
    node = group.node_tree.nodes.get(target.baked_node)
    if node and node.image:
        image = node.image
        # Set an explicit output path before saving; pack for editable .blend.
        print(target.name, tuple(image.size), image.colorspace_settings.name)
        image.pack()
```

The deprecated y_bake_channels is not registered in this pinned release. Without a viewport override, the upstream bake-target operator fails because space_data is None. Background Blender's existing startup VIEW_3D area supplies the needed context without patching upstream. Keep source layer images and masks; bake output maps do not replace editable authoring.

The actual fixture imports the upstream test color, metallic, roughness and bump images as one masked PBR layer, bakes Color, Metallic, Roughness, Height and Normal at 128 square, checks finite nonconstant RGB data and color-space tags, writes PNGs and packs the images into an editable .blend. Color uses sRGB; the other four use Non-Color. A separate quick-setup probe duplicated a masked solid-color layer. This is not a game-ready ORM or glTF export test, a full material-feature regression suite, or a visual accuracy claim.

## Reproduce

```sh
blender -b --factory-startup --python-exit-code 1 -P tests/test_curiomesh_agent.py -- ./curiomesh-test
blender -b --factory-startup --python-exit-code 1 -P tests/test_ucupaint_material.py -- ./ucupaint-test
```

Each uses a fresh output directory and writes a report plus local editable outputs. Use the existing AgentMesh UV, projection and export gates when moving these outputs into a runtime asset pipeline. Qualification evidence: [retopology and material receipt](../reports/qualification-retopo-material.json).

## Material Maker

The original Godot Material Maker runtime is now qualified for procedural material graph refinement and actual PBR texture export. See [Material Maker](MATERIAL_MAKER.md) for installation and the executed workflow. [LKS Baker](LKS_BAKER.md) provides complementary CPU map processing, not graph authoring.

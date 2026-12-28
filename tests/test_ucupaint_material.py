"""Exercise Ucupaint's real PBR layer and current bake-target API."""
import json
import os
import sys
from pathlib import Path

import bpy
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from agentmesh.toolkits import enable

out = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
out.mkdir(parents=True, exist_ok=False)
mod = enable("ucupaint")
assert enable("ucupaint") is mod
obj = bpy.context.active_object
mat = obj.active_material
if not mat:
    mat = bpy.data.materials.new("Material")
    mat.use_nodes = True
    obj.data.materials.append(mat)
assert bpy.ops.wm.y_quick_ypaint_node_setup(type="BSDF_PRINCIPLED") == {"FINISHED"}
group = next(n for n in mat.node_tree.nodes
             if n.type == "GROUP" and n.node_tree.yp.is_ypaint_node)
yp = group.node_tree.yp
assert [c.name for c in yp.channels] == ["Color", "Metallic", "Roughness", "Height", "Normal"]
texdir = Path(mod.__file__).parent / "tests" / "textures"
files = [{"name": f"blender_{name}.png"} for name in ("color", "metallic", "roughness", "bump")]
assert bpy.ops.wm.y_open_images_as_single_layer(
    files=files, directory=str(texdir) + os.sep, uv_map="UVMap",
    add_mask=True, mask_uv_name="UVMap", mask_color="WHITE") == {"FINISHED"}
assert len(yp.layers) == 1 and len(yp.layers[0].masks) == 1
assert all(yp.layers[0].channels[i].enable for i in range(4))
# The current API uses bake targets, not the deprecated y_bake_channels.
settings = yp.bake_target_global_settings
settings.use_custom_resolution = True
settings.width = settings.height = 128
settings.samples = 4
settings.fxaa = False
settings.bake_device = "CPU"
settings.uv_map = "UVMap"
settings.necessary_only = True
# Background Blender still has a startup screen; this explicit context
# satisfies Ucupaint's viewport-state preservation logic.
area = next(a for a in bpy.context.window.screen.areas if a.type == "VIEW_3D")
region = next(r for r in area.regions if r.type == "WINDOW")
with bpy.context.temp_override(area=area, region=region):
    assert bpy.ops.wm.y_bake_all_targets() == {"FINISHED"}
report = {}
expected = {"Color", "Metallic", "Roughness", "Height", "Normal"}
for target in yp.bake_targets:
    channel = target.name.rsplit(" ", 1)[-1]
    image = group.node_tree.nodes[target.baked_node].image
    assert tuple(image.size) == (128, 128)
    expected_cs = "sRGB" if channel == "Color" else "Non-Color"
    assert image.colorspace_settings.name == expected_cs
    pixels = np.empty(len(image.pixels), np.float32)
    image.pixels.foreach_get(pixels)
    rgb = pixels.reshape(-1, 4)[:, :3]
    assert np.isfinite(rgb).all()
    assert float(rgb.std()) > .005
    image.filepath_raw = str(out / (channel.lower() + ".png"))
    image.file_format = "PNG"
    image.save()
    image.pack()
    report[channel] = {"size": list(image.size), "colorspace": expected_cs,
                       "rgb_std": float(rgb.std()), "packed": bool(image.packed_file)}
assert set(report) == expected
# The layered source remains editable; bake outputs are independent images.
assert len(yp.layers) == 1 and len(yp.layers[0].masks) == 1
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(out / "layered-material.blend"))
(out / "report.json").write_text(json.dumps(report, indent=2) + "\n")
print(json.dumps(report), flush=True)

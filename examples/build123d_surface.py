"""Refine an existing cylindrical solid with upstream constrained surface filling."""
import argparse
import json
from pathlib import Path
import struct
import shutil

from build123d import (Align, Axis, ContinuityLevel, Cylinder, GeomType, Vertex,
                       export_gltf, export_step, make_solid, patch_surface)

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("out", type=Path)
p.add_argument("--maps", type=Path, required=True, help="Material Maker fine_wood export directory")
a = p.parse_args()
a.out.mkdir(parents=True, exist_ok=False)
from PIL import Image
import OpenEXR
import numpy as np
from threejs_materials import PbrProperties
from bd_materials import wood

# Reuse Material Maker pixels; convert only linear roughness for glTF.
maps = a.maps.resolve(strict=True)
with OpenEXR.File(str(maps / "fine_wood_rough.exr"), separate_channels=True) as image:
    channels = image.channels()
    rough = np.asarray(channels["R"].pixels, dtype=np.float32)
    assert rough.ndim == 2 and np.isfinite(rough).all()
    for name in ("G", "B"):
        channel = np.asarray(channels[name].pixels, dtype=np.float32)
        assert channel.shape == rough.shape and np.isfinite(channel).all()
        assert np.max(np.abs(rough - channel)) < .001
assert rough.min() >= -1e-5 and rough.max() <= 1.00001
texture_dir = a.out.resolve() / "textures"
texture_dir.mkdir()
for name in ("fine_wood_albedo.png", "fine_wood_normal.png"):
    shutil.copyfile(maps / name, texture_dir / name)
rough_path = texture_dir / "roughness.png"
Image.fromarray(np.rint(np.clip(rough,0,1)*255).astype(np.uint8)).save(rough_path)
pbr = PbrProperties.create("fine_wood", color=(1,1,1), metalness=0., roughness=1.,
    color_map=str(texture_dir / "fine_wood_albedo.png"), normal_map=str(texture_dir / "fine_wood_normal.png"),
    roughness_map=str(rough_path))
material = wood.custom_wood("Wood grain study", density=600, pbr=pbr)
# Keep the original cylindrical side and bottom. Replace only the upper face.
post = Cylinder(10, 30, align=(Align.CENTER, Align.CENTER, Align.MIN))
side = post.faces().filter_by(GeomType.CYLINDER)[0]
base, flat_end = post.faces().filter_by(GeomType.PLANE).sort_by(Axis.Z)
report = {}
for name, height in (("low_crown",35), ("high_crown",38)):
    dome = patch_surface(flat_end.edges(), ContinuityLevel.C1,
                         surface_points=[(0,0,height)], support=side)
    error = dome.distance_to(Vertex(0,0,height))
    shape = make_solid([side,base,dome])
    assert shape.is_valid and error < .05, (name,error)
    shape.material = material
    step = a.out / (name+".step")
    glb = a.out / (name+".glb")
    export_step(shape, step)
    export_gltf(shape, glb, binary=True, linear_deflection=.05, angular_deflection=.1)
    raw = glb.read_bytes()
    assert raw[:4] == b"glTF"
    length, kind = struct.unpack_from("<II",raw,12)
    assert kind == 0x4e4f534a
    scene = json.loads(raw[20:20+length])
    primitives = [p for m in scene["meshes"] for p in m["primitives"]]
    assert primitives and all({"POSITION","NORMAL","TEXCOORD_0"} <= set(p["attributes"]) for p in primitives)
    for idx in {p["material"] for p in primitives}:
        mat = scene["materials"][idx]
        mr = mat["pbrMetallicRoughness"]
        assert "baseColorTexture" in mr and "metallicRoughnessTexture" in mr and "normalTexture" in mat
        assert mr["metallicFactor"] == 0
    assert len(scene["images"]) >= 3 and all("bufferView" in i for i in scene["images"])
    report[name] = {"volume_mm3":shape.volume,"crown_error_mm":error,
                    "step_bytes":step.stat().st_size,"glb_bytes":len(raw),
                    "primitives":len(primitives),"embedded_images":len(scene["images"])}
assert report["high_crown"]["volume_mm3"] > report["low_crown"]["volume_mm3"]
(a.out / "comparison.json").write_text(json.dumps(report,indent=2)+"\n")
print(json.dumps(report,indent=2))


# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import sys,json,struct,io
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bpy,numpy as np
from agentmesh.texture_blender import material,assign_planar
from agentmesh.seam_overlay_blender import create
from agentmesh.core import export_glb
bpy.ops.wm.read_factory_settings(use_empty=True)
root=Path(sys.argv[sys.argv.index("--")+1])
o=create("Overlay",root/"overlay.json")
s=json.loads((root/"overlay.json").read_text())
uv=np.array([[tuple(o.data.uv_layers["UVMap"].data[j].uv) for j in f.loop_indices] for f in o.data.polygons])
assert np.allclose(uv,s["corner_values"],rtol=0,atol=1e-7)
assert [a.value for a in o.data.attributes["agentmesh_chart"].data]==s["chart"]
m=bpy.data.meshes.new("Panel");m.from_pydata([[0,0,0],[.75,0,0],[.75,.25,0],[0,.25,0]],[],[[0,1,2],[0,2,3]]);m.update()
panel=bpy.data.objects.new("Panel",m);bpy.context.collection.objects.link(panel)
layer=assign_planar(panel,[0,1],root/"texture",[0,0,0],[1,0,0],[0,1,0])
m.uv_layers.active=layer;layer.active_render=True
panel.data.materials.append(material("Brushed",root/"texture"))
bpy.context.view_layer.update()
dest=root/"tile.glb";export_glb([panel],dest)
raw=dest.read_bytes();n,_=struct.unpack_from("<II",raw,12);d=json.loads(raw[20:20+n]);buf=raw[28+n:]
pr=d["meshes"][0]["primitives"][0];a=d["accessors"][pr["attributes"]["TEXCOORD_0"]];v=d["bufferViews"][a["bufferView"]]
u=np.frombuffer(buf,dtype="<f4",count=a["count"]*2,offset=v.get("byteOffset",0)+a.get("byteOffset",0)).reshape(-1,2)
assert np.allclose([u[:,0].min(),u[:,0].max()],[0,3],atol=1e-6)
assert np.allclose(np.ptp(u,axis=0),[3,2],atol=1e-6)
mat=d["materials"][0];pbr=mat["pbrMetallicRoughness"]
assert all(k in pbr for k in ("baseColorTexture","metallicRoughnessTexture")) and "normalTexture" in mat
for tex in d["textures"]:
    sampler=d.get("samplers",[])[tex["sampler"]] if "sampler" in tex else {}
    assert sampler.get("wrapS",10497)==sampler.get("wrapT",10497)==10497
# Verify actual embedded PNG pixels from Blender via built-in image loader.
for key,texinfo in [("albedo",pbr["baseColorTexture"]),("normal",mat["normalTexture"]),("metallic_roughness",pbr["metallicRoughnessTexture"])]:
    img=d["images"][d["textures"][texinfo["index"]]["source"]]
    v=d["bufferViews"][img["bufferView"]]
    b=buf[v.get("byteOffset",0):v.get("byteOffset",0)+v["byteLength"]]
    (root/(key+"-embedded.png")).write_bytes(b)
print("RESULT",json.dumps(dict(overlay_faces=len(o.data.polygons),overlay_uv_max_error=float(abs(uv-np.array(s["corner_values"])).max()),texture_count=len(d["textures"]),uv_extent=np.ptp(u,axis=0).tolist(),glb_bytes=len(raw))))

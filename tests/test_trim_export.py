
# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import sys,json,struct
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bpy,numpy as np
from agentmesh.trim_blender import assign,material
from agentmesh.core import export_glb
from agentmesh.seam_transfer import transfer_uv
bpy.ops.wm.read_factory_settings(use_empty=True)
folder=Path(sys.argv[sys.argv.index("--")+1])
def mesh(name,p,f):
    m=bpy.data.meshes.new(name);m.from_pydata(p,[],f);m.update()
    o=bpy.data.objects.new(name,m);bpy.context.collection.objects.link(o);return o
p=[[0,0,0],[.75,0,0],[.75,.08,0],[0,.08,0]]
f=[[0,1,2],[0,2,3]]
o=mesh("Trim panel",p,f)
spec=json.loads((folder/"trim.json").read_text())
assign(o,[0,1],spec["bands"]["strip"],[0,0,0],[1,0,0],[0,1,0])
o.data.uv_layers.active=o.data.uv_layers["TrimUV"]
o.data.uv_layers["TrimUV"].active_render=True
m=material("Trim",folder);o.data.materials.append(m)
bpy.context.view_layer.update()
target=mesh("Transferred",[[x,y,z+.0005] for x,y,z in p],f)
bpy.context.view_layer.update()
l,r=transfer_uv(o,target,[7,7],[7,7],source_layer="TrimUV",max_distance_m=.001)
a=np.array([tuple(x.uv) for x in o.data.uv_layers["TrimUV"].data])
b=np.array([tuple(x.uv) for x in l.data]);assert np.allclose(a,b,atol=1e-6)
out=folder/"trim-runtime.glb";export_glb([o],out)
raw=out.read_bytes();n,_=struct.unpack_from("<II",raw,12);doc=json.loads(raw[20:20+n]);buf=raw[28+n:]
pr=doc["meshes"][0]["primitives"][0];acc=doc["accessors"][pr["attributes"]["TEXCOORD_0"]];view=doc["bufferViews"][acc["bufferView"]]
uv=np.frombuffer(buf,dtype="<f4",count=acc["count"]*2,offset=view.get("byteOffset",0)+acc.get("byteOffset",0)).reshape(-1,2)
assert np.allclose([uv[:,0].min(),uv[:,0].max()],[0,3],atol=1e-6)
mat=doc["materials"][0];pbr=mat["pbrMetallicRoughness"]
assert "baseColorTexture" in pbr and "metallicRoughnessTexture" in pbr and "normalTexture" in mat
for tex in doc["textures"]:
    sampler=doc.get("samplers",[])[tex["sampler"]] if "sampler" in tex else {}
    assert sampler.get("wrapS",10497)==10497
print("RESULT",json.dumps(dict(exported_uv_u=[float(uv[:,0].min()),float(uv[:,0].max())],texture_count=len(doc["textures"]),source_transfer_max_uv_error=float(abs(a-b).max()),direct_glb_bytes=len(raw),normal_and_mr_bound=True)))

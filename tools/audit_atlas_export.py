"""Structural/embedded texture audit. Not Khronos conformance validation."""

# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import sys, json, struct, io
from pathlib import Path
import numpy as np
from PIL import Image
import trimesh
from agentmesh.host import glb_structure,uv_audit
from finish_atlas import sha

def audit(folder,filename="finished.glb"):
    folder=Path(folder);path=folder/filename
    structure=glb_structure(path)
    assert structure["primitives"]==structure["materials"]==1
    assert structure["images"]==3
    assert all(set(a)=={"POSITION","NORMAL","TANGENT","TEXCOORD_0","TEXCOORD_1"} for a in structure["attributes"])
    data=path.read_bytes();n=struct.unpack_from("<I",data,12)[0]
    doc=json.loads(data[20:20+n]);bin_size,kind=struct.unpack_from("<I4s",data,20+n)
    assert kind==b"BIN\0" and 28+n+bin_size==len(data)
    material=doc["materials"][0];pbr=material["pbrMetallicRoughness"]
    mapping={"albedo":pbr["baseColorTexture"],"normal":material["normalTexture"],"metallic_roughness":pbr["metallicRoughnessTexture"]}
    checked={}
    for name,tex in mapping.items():
        assert tex.get("texCoord",0)==0
        image=doc["images"][doc["textures"][tex["index"]]["source"]]
        assert image["mimeType"]=="image/png"
        view=doc["bufferViews"][image["bufferView"]];assert view["buffer"]==0
        start=view.get("byteOffset",0);end=start+view["byteLength"]
        assert 0<=start<end<=bin_size
        with Image.open(io.BytesIO(data[28+n+start:28+n+end])) as im:
            actual=np.asarray(im.convert("RGB"))
        expected=np.asarray(Image.open(folder/"finished"/(name+".png")).convert("RGB"))
        assert np.array_equal(actual,expected),name
        checked[name]=True
    manifest_path=folder/"finished"/"finished.json"
    manifest=json.loads(manifest_path.read_text()) if manifest_path.is_file() else {}
    if "occlusion" in manifest:
        from agentmesh.orm import audit_packed_ao
        checked["occlusion"]=audit_packed_ao(path,material["name"],folder/"finished"/"metallic_roughness.png")
    scene=trimesh.load(path,force="scene",process=False)
    count=sum(len(m.faces) for m in scene.geometry.values())
    assert count==structure["triangles"]
    uv1=uv_audit(json.loads((folder/"export-metrics.json").read_text())["uv1"])
    assert not any(uv1[k] for k in ("overlap_pairs","outside","degenerate"))
    return dict(structure=structure,embedded_texture_pixels_equal=checked,
        trimesh_triangles=count,uv1=uv1,glb_sha256=sha(path),
        khronos_status="not_executed")
if __name__=="__main__":
    result=audit(Path(sys.argv[1]));print(json.dumps(result,indent=2))

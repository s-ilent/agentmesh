"""Check actual CurioMesh baked GLB and UVs using the existing host audit."""
import json
from pathlib import Path
import struct
import sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from agentmesh.host import uv_audit,glb_structure
out=Path(sys.argv[1])
b=(out/"organic.glb").read_bytes()
n,kind=struct.unpack_from("<I4s",b,12)
assert kind==b"JSON"
d=json.loads(b[20:20+n])
bl,kind=struct.unpack_from("<I4s",b,20+n)
assert kind==b"BIN\x00"
buf=b[28+n:28+n+bl]
def accessor(i):
    ac=d["accessors"][i];v=d["bufferViews"][ac["bufferView"]]
    dtype=np.dtype({5121:"u1",5123:"<u2",5125:"<u4",5126:"<f4"}[ac["componentType"]])
    count={"SCALAR":1,"VEC2":2,"VEC3":3,"VEC4":4}[ac["type"]]
    return np.ndarray((ac["count"],count),dtype,buffer=buf,offset=v.get("byteOffset",0)+ac.get("byteOffset",0),
        strides=(v.get("byteStride",dtype.itemsize*count),dtype.itemsize))
tris=[]
for mesh in d["meshes"]:
    for p in mesh["primitives"]:
        attrs=p["attributes"]
        assert {"POSITION","NORMAL","TANGENT","TEXCOORD_0"}<=set(attrs)
        assert "normalTexture" in d["materials"][p["material"]]
        uv=accessor(attrs["TEXCOORD_0"])
        ix=accessor(p["indices"]).reshape(-1,3)
        tris.extend(uv[ix])
audit=uv_audit(tris)
assert audit["outside"]==audit["degenerate"]==audit["overlap_pairs"]==0,audit
report=json.loads((out/"report.json").read_text())
report.update(exported=glb_structure(out/"organic.glb"),exported_uv_audit=audit)
(out/"report.json").write_text(json.dumps(report,indent=2)+"\n")
print(json.dumps(report,indent=2))

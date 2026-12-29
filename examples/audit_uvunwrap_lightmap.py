"""Check actual exported lightmap UVs and verify compression-block ownership."""
import argparse
import json
from pathlib import Path
import struct
import sys
import numpy as np
from PIL import Image,ImageDraw
from shapely.geometry import Polygon,box
from shapely.strtree import STRtree
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from agentmesh.host import uv_audit,glb_structure

p=argparse.ArgumentParser(description=__doc__)
p.add_argument("out",type=Path)
a=p.parse_args()
report=json.loads((a.out/"report.json").read_text())
data=np.load(a.out/"lightmap-triangles.npz")
tris=data["triangles"]
charts=data["chart"]
stats=uv_audit(tris)
assert stats["outside"]==stats["degenerate"]==stats["overlap_pairs"]==0,stats
# Check true positive-area chart ownership of 4x4 blocks, not just pixel centers.
size=report["page_size"]
owners={}
for t,chart in zip(tris,charts):
    poly=Polygon(t.astype(np.float64)*size)
    lo=np.floor(np.min(t,axis=0)*size/4).astype(int)
    hi=np.floor(np.max(t,axis=0)*size/4).astype(int)
    for y in range(max(0,lo[1]),min(size//4-1,hi[1])+1):
        for x in range(max(0,lo[0]),min(size//4-1,hi[0])+1):
            if poly.intersection(box(x*4,y*4,x*4+4,y*4+4)).area<=1e-7:continue
            previous=owners.setdefault((x,y),int(chart))
            assert previous==int(chart),("Shared compression block",x,y,previous,int(chart))
b=(a.out/"lightmap.glb").read_bytes()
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
actual=[]
for m in d["meshes"]:
    for prim in m["primitives"]:
        attr=prim["attributes"]
        assert {"TEXCOORD_0","TEXCOORD_1","TANGENT"}<=set(attr),attr
        ix=accessor(prim["indices"]).reshape(-1,3)
        uv=accessor(attr["TEXCOORD_1"])
        actual.extend(uv[ix])
actual=np.asarray(actual)
astats=uv_audit(actual)
assert len(actual)==len(tris)
assert astats["outside"]==astats["degenerate"]==astats["overlap_pairs"]==0,astats
assert abs(astats["occupancy"]-stats["occupancy"])<1e-6
# glTF flips V; compare sorted canonical per-triangle corner sets.
def canonical(t):
    arr=np.round(t.astype(np.float64),6)
    arr=np.array([sorted(map(tuple,tri)) for tri in arr])
    return np.array(sorted(map(tuple,arr.reshape(-1,6))))
expected=tris.copy()
expected[:,:,1]=1-expected[:,:,1]
assert np.allclose(canonical(actual),canonical(expected),rtol=0,atol=2e-6)
structure=glb_structure(a.out/"lightmap.glb")
assert all(x["albedo"]==0 and x["normal"]==0 for x in structure["texture_coordinates"])
im=Image.new("RGB",(size,size),(18,20,24))
draw=ImageDraw.Draw(im)
for t,c in zip(tris,charts):
    k=int(c)
    color=tuple(70+(k*f+offset)%170 for f,offset in [(53,20),(97,45),(137,70)])
    draw.polygon([(float(x)*size,(1-float(y))*size) for x,y in t],fill=color)
im.save(a.out/"lightmap-atlas.png")
report.update({"original_uv1_audit":stats,"exported_uv1_audit":astats,"owned_blocks":len(owners),
               "shared_positive_area_blocks":0,"exported":structure,"exported_uv1_correspondence":True})
(a.out/"report.json").write_text(json.dumps(report,indent=2)+"\n")
print(json.dumps(report,indent=2))

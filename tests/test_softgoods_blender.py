
# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bpy,numpy as np
from agentmesh import primitives
from agentmesh.core import diagnostics
from agentmesh.seam_transfer import transfer,audit_corner_continuity
from agentmesh.trim import layout
from agentmesh.trim_blender import assign
bpy.ops.wm.read_factory_settings(use_empty=True)
shape=dict(kind="cushion",width=.5,depth=.4,thickness=.1,low_segments=24,high_segments=64,low_rings=5,high_rings=12)
reports={}
for high in (False,True):
    for kind in ("cushion","piping"):
        o=primitives.build(kind,{**shape,"kind":kind,"radius":.002},high=high)
        d=diagnostics(o);assert d["nonmanifold_edges"]==0 and d["degenerate_faces"]==0 and d["volume_m3"]>0
        reports[kind+("_high" if high else "_low")]=d
# Two triangles share a physical edge but occupy different UV charts.
p=np.array([[0,0,0],[1,0,0],[1,1,0],[0,1,0]],float)
f=np.array([[0,1,2],[0,2,3]])
c=np.array([10,20])
uv=np.array([[[0,0],[.3,0],[.3,.3]],[[.6,.6],[.9,.9],[.6,.9]]])
audit_corner_continuity(f,c,uv)
out,r=transfer(p,f,c,uv,p+np.array([0,0,.001]),f,c,max_distance_m=.002)
assert np.allclose(out,uv,atol=1e-7)
assert not np.allclose(out[0,0],out[1,0])
assert np.all(r["parent"][0]==0) and np.all(r["parent"][1]==1)
negative=[]
for name,fn in [
    ("unknown chart",lambda:transfer(p,f,c,uv,p,f,[10,30],max_distance_m=.002)),
    ("normal reversal",lambda:transfer(p,f,c,uv,p,f[:,::-1],c,max_distance_m=.002)),
    ("distant target",lambda:transfer(p,f,c,uv,p+[0,0,.2],f,c,max_distance_m=.002)),
    ("collapsed seam label",lambda:audit_corner_continuity(f,[10,10],uv))
]:
    try:fn()
    except ValueError as e:negative.append({"case":name,"error":str(e)})
    else:raise AssertionError(name)
box=primitives.box("trim receiver",(.75,.08,.01))
layer=box.data.uv_layers.new(name="Untouched")
for x in layer.data:x.uv=(.25,.75)
original=np.array([tuple(x.uv) for x in layer.data])
spec=layout(128,128,[dict(id="strip",height_px=40,repeat_m=.25,height_m=.08)],gutter=8)
faces=[x.index for x in box.data.polygons if x.normal.z>.99]
trim=assign(box,faces,spec["bands"]["strip"],[-.375,-.04,.005],[1,0,0],[0,1,0])
q=np.array([tuple(trim.data[i].uv) for j in faces for i in box.data.polygons[j].loop_indices])
assert np.allclose([q[:,0].min(),q[:,0].max()],[0,3],atol=1e-6)
assert np.array_equal(original,np.array([tuple(x.uv) for x in layer.data]))
print("RESULT",json.dumps(dict(solids=reports,seam_transfer={"max_distance_m":r["max_distance_m"],"parent":r["parent"].tolist(),"max_uv_error":float(abs(out-uv).max())},trim_uv=q.tolist(),original_uv_unchanged=True,negative_controls=negative)))

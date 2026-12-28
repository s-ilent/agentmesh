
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
from agentmesh.cloth import drape
from agentmesh.mesh_inspect import evaluated
bpy.ops.wm.read_factory_settings(use_empty=True)
def make(name,p,f):
    m=bpy.data.meshes.new(name);m.from_pydata(p,[],f);m.update()
    o=bpy.data.objects.new(name,m);bpy.context.collection.objects.link(o)
    return o
n=13
p=np.array([[.6*x/(n-1)-.3,.6*y/(n-1)-.3,.2] for y in range(n) for x in range(n)])
f=[[y*n+x,y*n+x+1,(y+1)*n+x+1,(y+1)*n+x] for y in range(n-1) for x in range(n-1)]
garment=make("fabric",p.tolist(),f)
uv=garment.data.uv_layers.new(name="Original")
for face in garment.data.polygons:
    for i in face.loop_indices:
        x,y,z=p[garment.data.loops[i].vertex_index];uv.data[i].uv=(x+.3,y+.3)
body=make("ground",[[-1,-1,0],[1,-1,0],[1,1,0],[-1,1,0]],[[0,1,2,3]])
bpy.context.view_layer.update()
src,_=evaluated(garment);scene=bpy.context.scene;source_uv=[tuple(x.uv) for x in uv.data]
out,r=drape(garment,[body],pins=[0,n-1],frames=22,quality=5,collision_distance_m=.004,max_move_m=.8,max_strain=.5)
q,_=evaluated(out)
assert bpy.context.scene==scene and not any(s.name.startswith("AM temporary cloth") for s in bpy.data.scenes)
assert np.array_equal(evaluated(garment)[0],src)
assert [tuple(x.uv) for x in out.data.uv_layers["Original"].data]==source_uv
assert q[:,2].min()<.15 and q[:,2].min()>-.003
r["min_z_m"]=float(q[:,2].min());r["source_min_z_m"]=float(src[:,2].min());r["uv_exact"]=True
print("RESULT",json.dumps(r))

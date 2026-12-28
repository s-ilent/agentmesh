import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import bpy,numpy as np
from mathutils import Matrix
from agentmesh.registration_blender import export_mesh,aligned_copy
from agentmesh.mesh_inspect import evaluated
bpy.ops.wm.read_factory_settings(use_empty=True)
a=sys.argv[sys.argv.index("--")+1:]
out=Path(a[0]);out.mkdir(exist_ok=False)
bpy.ops.mesh.primitive_cube_add(size=.1)
o=bpy.context.object;o.name="source";o.location=(.02,-.03,.05)
o.rotation_euler=(.1,.3,.5)
bpy.context.view_layer.update()
p,f=evaluated(o);uv=[tuple(x.uv) for x in o.data.uv_layers.active.data]
m=np.array([[0,-1,0,.2],[1,0,0,-.1],[0,0,1,.03],[0,0,0,1]],float)
q=aligned_copy(o,m)
r,g=evaluated(q)
assert np.max(abs(r-(p@m[:3,:3].T+m[:3,3])))<1e-7
assert np.array_equal(evaluated(o)[0],p) and np.array_equal(f,g)
assert uv==[tuple(x.uv) for x in q.data.uv_layers.active.data]
export_mesh(q,out/"aligned.json")
d=json.loads((out/"aligned.json").read_text())
assert np.array_equal(d["vertices"],r)
print("RESULT",json.dumps(dict(max_world_error_m=float(np.max(abs(r-(p@m[:3,:3].T+m[:3,3])))),uv_exact=True,source_unchanged=True,exported_triangles=len(g))))

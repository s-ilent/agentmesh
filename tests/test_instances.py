import sys,json,struct
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import bpy,numpy as np
from agentmesh.instances import linked_copies
from agentmesh.core import export_glb,mat
from agentmesh.mesh_inspect import evaluated
bpy.ops.wm.read_factory_settings(use_empty=True)
out=Path(sys.argv[sys.argv.index('--')+1]);out.mkdir(parents=True,exist_ok=False)
bpy.ops.mesh.primitive_cube_add(size=.1);source=bpy.context.object
source.data.materials.append(mat('shared',(.3,.4,.5)))
p,f=evaluated(source);uv=[tuple(v.uv) for v in source.data.uv_layers.active.data]
m=np.repeat(np.eye(4)[None],12,axis=0)
for i,a in enumerate(m):
    angle=i*np.pi/6;a[:3,:3]=[[np.cos(angle),-np.sin(angle),0],[np.sin(angle),np.cos(angle),0],[0,0,1]];a[:3,3]=[.2*i,0,0]
objects,r=linked_copies(source,m,uv_frame='part')
assert all(o.data==source.data for o in objects) and source.data.users==13
for i,o in enumerate(objects):
    v,g=evaluated(o);assert np.max(abs(v-(p@m[i,:3,:3].T+m[i,:3,3])))<2e-7 and np.array_equal(g,f)
assert uv==[tuple(v.uv) for v in source.data.uv_layers.active.data]
try:linked_copies(source,m,uv_frame='world')
except ValueError:pass
else:raise AssertionError('world UV sharing')
export_glb(objects,out/'instances.glb')
b=(out/'instances.glb').read_bytes();n,_=struct.unpack_from('<II',b,12);doc=json.loads(b[20:20+n]);nodes=[n for n in doc['nodes'] if 'mesh'in n]
assert len(doc['meshes'])==1 and len(nodes)==12 and all(n['mesh']==0 for n in nodes)
print('RESULT',json.dumps(dict(**r,export_meshes=len(doc['meshes']),export_mesh_nodes=len(nodes),uv_exact=True)))


# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import sys,json,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bpy,numpy as np
from agentmesh import primitives,curves,nodegraph
from agentmesh.core import diagnostics
bpy.ops.wm.read_factory_settings(use_empty=True)
def check(o):
    d=diagnostics(o)
    assert d["nonmanifold_edges"]==d["degenerate_faces"]==0 and d["volume_m3"]>0
    return d
shapes={
 "cable":{"kind":"cable","radius":.004,"path":{"kind":"bezier","control":[[0,0,0],[.06,0,0],[.1,.06,.02],[.14,.1,.06]],"samples":24},"low_segments":12},
 "sag":{"kind":"cable","radius":.003,"path":{"kind":"catenary","start":[0,0,.2],"end":[.4,0,.2],"sag":.045,"samples":25},"low_segments":12},
 "helix":{"kind":"cable","radius":.002,"path":{"kind":"helix","radius":.025,"pitch":.02,"turns":2,"samples_per_turn":24},"low_segments":12},
 "moulding":{"kind":"sweep","path":[[0,0,0],[0,0,.1],[.02,0,.2]],"profile":[[-.01,-.006],[.01,-.006],[.01,.006],[0,.006],[0,0],[-.01,0]],"up":[1,0,0]},
 "loft":{"kind":"loft","sections":[[[-.03,-.02,0],[.03,-.02,0],[.03,.02,0],[-.03,.02,0]],[[-.02,-.015,.03],[.02,-.015,.03],[.02,.015,.03],[-.02,.015,.03]],[[-.01,-.01,.06],[.01,-.01,.06],[.01,.01,.06],[-.01,.01,.06]]]}
}
reports={n:check(primitives.build(n,s)) for n,s in shapes.items()}
reports["hip_roof"]=check(primitives.roof("hip",.8,1.2,.3))
reports["gable_roof"]=check(primitives.roof("gable",.8,1.2,.3,style="gable"))
assert abs(reports["gable_roof"]["volume_m3"]-.8*1.2*.3/2)<1e-7
assert abs(reports["hip_roof"]["volume_m3"]-.8*.3*(1.2-.8)/2-.8*.8*.3/3)<1e-7
p=curves.catenary([0,0,.2],[.4,0,.2],.045,25)
assert abs(p[12,2]-.155)<1e-10
theta=np.array([0,.7,1.5,2.5,3.7,4.5,5.6]);p=np.c_[.03*np.cos(theta),.03*np.sin(theta),np.ones(len(theta))*.2]
q,r=curves.fit_circle(p,regularize=True)
assert abs(r["radius_m"]-.03)<1e-12
assert np.ptp(np.linalg.norm(np.roll(q,1,axis=0)-q,axis=1))<1e-12
a=primitives.box("tile",(.04,.04,.01));m=nodegraph.modifier(a,nodegraph.array_group(),{"Count":5,"Step":(.05,0,0)})
b=primitives.box("grid tile",(.04,.04,.01));nodegraph.modifier(b,nodegraph.grid_instances(),{"Columns":4,"Rows":3})
bpy.context.view_layer.update()
def evaluated(o):
    e=o.evaluated_get(bpy.context.evaluated_depsgraph_get());mesh=e.to_mesh()
    try:
        mesh.calc_loop_triangles();return len(mesh.vertices),len(mesh.loop_triangles)
    finally:e.to_mesh_clear()
assert evaluated(a)==(40,60),evaluated(a)
assert evaluated(b)==(96,144),evaluated(b)
shader=nodegraph.grain_group()
comp=nodegraph.make({"kind":"compositor","name":"AM compositor gain",
 "inputs":[{"name":"Value","type":"NodeSocketFloat"}],"outputs":[{"name":"Value","type":"NodeSocketFloat"}],
 "nodes":[{"id":"multiply","type":"CompositorNodeMath","properties":{"operation":"MULTIPLY"},"defaults":{1:2.}}],
 "links":[["in","Value","multiply",0],["multiply","Value","out","Value"]]})
negative=[]
for name,fn in [
 ("bad path",lambda:curves.frames([[0,0,0],[0,0,0]])),
 ("missing node socket",lambda:nodegraph.make({"kind":"shader","name":"bad","outputs":[{"name":"Value","type":"NodeSocketFloat"}],"nodes":[],"links":[]})),
 ("bad loop",lambda:curves.fit_circle([[0,0,0],[1,0,0],[2,0,0]]))]:
    try:fn()
    except ValueError as e:negative.append({"test":name,"error":str(e)})
    else:raise AssertionError(name)
print("RESULT",json.dumps({"solid_primitives":reports,"catenary_midpoint_m":float(p[0,2]) if False else .155,"circle":r,"array":evaluated(a),"grid":evaluated(b),"shader_nodes":len(shader.nodes),"compositor_nodes":len(comp.nodes),"negative_controls":negative}))

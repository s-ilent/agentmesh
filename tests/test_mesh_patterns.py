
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
from agentmesh import primitives,mesh_edit,patterns,nodegraph,material_layers
from agentmesh.core import diagnostics,select
bpy.ops.wm.read_factory_settings(use_empty=True)
# Source solid with missing top face: bounded hole fill.
q=bpy.data.meshes.new("open")
q.from_pydata([(-.05,-.05,0),(.05,-.05,0),(.05,.05,0),(-.05,.05,0),(-.05,-.05,.04),(.05,-.05,.04),(.05,.05,.04),(-.05,.05,.04)],[],[(3,2,1,0),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)])
q.update();o=bpy.data.objects.new("open",q);bpy.context.collection.objects.link(o)
bpy.context.view_layer.update()
fixed,r=mesh_edit.repair(o,fill_holes_max_edges=4)
assert r["before"]["nonmanifold_edges"]==4 and r["after"]["nonmanifold_edges"]==0 and len(o.data.polygons)==5
assert abs(r["after"]["volume_m3"]-.0004)<1e-9
# Actual native remesher on curved closed object, source left untouched.
bpy.ops.mesh.primitive_uv_sphere_add(segments=32,ring_count=16,radius=.05)
sphere=bpy.context.object
for uv in list(sphere.data.uv_layers):sphere.data.uv_layers.remove(uv)
sphere.data.materials.append(bpy.data.materials.new("Source material"))
before=diagnostics(sphere)
q,quad=mesh_edit.remesh(sphere,mode="quad",target_faces=180,max_error_m=.006)
v,voxel=mesh_edit.remesh(sphere,mode="voxel",voxel_m=.005,max_error_m=.008)
assert diagnostics(sphere)==before
assert q.data.materials[0]==v.data.materials[0]==sphere.data.materials[0]
assert quad["after"]["triangles"]<before["triangles"]
assert all(len(p.vertices)==4 for p in q.data.polygons)
negative=[]
try:mesh_edit.remesh(sphere,mode="voxel",voxel_m=.01,max_error_m=1e-8)
except ValueError as e:negative.append(str(e))
else:raise AssertionError("Bad remesh accepted")
sphere.data.uv_layers.new(name="Protected")
try:mesh_edit.repair(sphere)
except ValueError as e:negative.append(str(e))
else:raise AssertionError("UV mesh accepted")
def counts(o):
    e=o.evaluated_get(bpy.context.evaluated_depsgraph_get());m=e.to_mesh()
    try:m.calc_loop_triangles();return len(m.vertices),len(m.loop_triangles)
    finally:e.to_mesh_clear()
radial=primitives.box("radial",(.01,.02,.004))
nodegraph.modifier(radial,patterns.radial_instances(),{"Count":8,"Radius":.08})
carrier=primitives.box("carrier",(.1,.1,.1));motif=primitives.box("motif",(.01,.01,.02))
nodegraph.modifier(carrier,patterns.face_instances(),{"Motif":motif,"Scale":(1.,1.,1.)})
bpy.context.view_layer.update()
assert counts(radial)==(64,96),counts(radial)
assert counts(carrier)==(48,72),counts(carrier)
e=carrier.evaluated_get(bpy.context.evaluated_depsgraph_get());mesh=e.to_mesh()
try:
    pts=np.array([tuple(v.co) for v in mesh.vertices])
    face_extent=np.ptp(pts,axis=0)
    assert np.allclose(face_extent,[.12,.12,.12],atol=1e-5),face_extent
finally:e.to_mesh_clear()
wire_mesh=bpy.data.meshes.new("Wire paths")
wire_mesh.from_pydata([(0,0,0),(.1,0,0),(0,.05,0),(.1,.05,0)],[(0,1),(2,3)],[])
wire=bpy.data.objects.new("Wire paths",wire_mesh);bpy.context.collection.objects.link(wire)
nodegraph.modifier(wire,patterns.wire_lattice(),{"Radius":.002,"Sides":8})
bpy.context.view_layer.update()
assert counts(wire)==(32,56),counts(wire)
# Nested group linking.
sub=nodegraph.grain_group()
parent=nodegraph.make(dict(kind="shader",name="Nested",
    inputs=[dict(name="Position",type="NodeSocketVector")],
    outputs=[dict(name="Mask",type="NodeSocketFloat")],
    nodes=[dict(id="g",type="ShaderNodeGroup",group="grain")],
    links=[["in","Position","g","Position"],["g","Mask","out","Mask"]]),groups={"grain":sub})
assert parent.nodes["g"].node_tree==sub
masks={k:len(nodegraph.make(material_layers.mask_spec(k)).nodes) for k in ("noise","cells","weave","brick")}
print("RESULT",json.dumps(dict(repair=r,quad=quad,voxel=voxel,negative=negative,radial=counts(radial),face_instances=counts(carrier),face_instance_extent_m=face_extent.tolist(),nested_group=True,wire_lattice=counts(wire),masks=masks)))

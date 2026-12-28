import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import bpy,numpy as np
from agentmesh import primitives
from agentmesh.core import mat,select,triangulate
from agentmesh.refine import flatten_normals,align_planes,bevel_widths
bpy.ops.wm.read_factory_settings(use_empty=True)
def coords(o):return np.array([tuple(v.co) for v in o.data.vertices])
def uvs(o):return np.array([tuple(v.uv) for v in o.data.uv_layers.active.data])
def snapshot(o):
    return coords(o).copy(),uvs(o).copy(),[tuple(f.vertices) for f in o.data.polygons], [f.material_index for f in o.data.polygons]
def check(o,b,geometry=True):
    a=snapshot(o)
    if geometry:assert np.array_equal(a[0],b[0])
    assert np.array_equal(a[1],b[1]) and a[2:]==b[2:]
o=primitives.box("plate",(.16,.09,.025),bevel=.002,segments=4)
select(o)
if o.data.has_custom_normals:bpy.ops.mesh.customdata_custom_splitnormals_clear()
for f in o.data.polygons:f.use_smooth=True
o.data.uv_layers.new(name="Authored UV")
for i,uv in enumerate(o.data.uv_layers.active.data):uv.uv=((i%13)/13,(i%7)/7)
o.data.materials.clear();o.data.materials.append(mat("paint",(.3,.2,.1)));o.data.materials.append(mat("edge",(.5,.5,.5)))
for f in o.data.polygons:f.material_index=f.index%2
bpy.context.view_layer.update()
ids=[f.index for f in o.data.polygons if f.area>.001]
assert len(ids)==6
vg=o.vertex_groups.new(name="Retained weighting");vg.add([0,1],.6,"REPLACE")
before=snapshot(o)
q,n=flatten_normals(o,ids)
check(o,before);check(q,before)
assert abs(q.vertex_groups["Retained weighting"].weight(0)-.6)<1e-6
# Reapplying to an existing custom-normal mesh is stable.
q2,n2=flatten_normals(q,ids)
assert n2["before"]["passes"] and n2["after"]["passes"]
check(q2,before)
assert n["after"]["passes"] and not n["before"]["passes"]
# A skewed top and slanted right wall. Correct two planes at their shared
# vertices, keeping bottom vertices fixed.
bpy.ops.mesh.primitive_cube_add(size=1);a=bpy.context.object;a.name="skewed cabinet"
for v in a.data.vertices:
    v.co.x*=.12;v.co.y*=.08;v.co.z*=.06
    if v.co.z>0:v.co.z+=.0015*v.co.x/.06
    if v.co.x>0:v.co.x+=.001*v.co.z/.03
a.data.update();triangulate(a);select(a)
if a.data.has_custom_normals:bpy.ops.mesh.customdata_custom_splitnormals_clear()
bpy.context.view_layer.update()
top=[p.index for p in a.data.polygons if p.normal.z>.9]
right=[p.index for p in a.data.polygons if p.normal.x>.9]
a.data.uv_layers.new(name="Authored UV")
before_a=snapshot(a)
patches=[dict(faces=top,point_m=[0,0,.03],normal=[0,0,1]),dict(faces=right,point_m=[.06,0,0],normal=[1,0,0])]
bpy.context.view_layer.update()
r,p=align_planes(a,patches,max_move_m=.003,max_edge_strain=.06)
check(a,before_a);check(r,before_a,False)
assert p["max_plane_error_m"]<2e-6
# Two disjoint parallel vertical edges, deliberately different offsets.
bpy.ops.mesh.primitive_cube_add(size=.1);b=bpy.context.object
for uv in list(b.data.uv_layers):b.data.uv_layers.remove(uv)
select(b)
if b.data.has_custom_normals:bpy.ops.mesh.customdata_custom_splitnormals_clear()
co=coords(b);selected=[]
for e in b.data.edges:
    x,y=co[list(e.vertices)]
    if abs(x[2]-y[2])>.09 and x[0]*x[1]>0:selected.append(tuple(e.vertices))
assert len(selected)==2
protected=sorted(set(range(len(co)))-{i for e in selected for i in e})
out,bevel=bevel_widths(b,[dict(vertices=e,width_m=w) for e,w in zip(selected,[.001,.003])],segments=5,protected_vertices=protected,max_error_m=.004)
assert np.array_equal(coords(b),co)
# Each selected edge retains bevel tangent points at specified offset.
q=coords(out);measured=[]
for e,w in zip(selected,[.001,.003]):
    a0=co[e[0]]
    for axis in (0,1):
        target=a0.copy();target[axis]-=np.sign(target[axis])*w
        assert np.linalg.norm(q-target,axis=1).min()<2e-6,(w,target,q)
    measured.append(w)
bad=[]
for name,fn in [
    ("movement budget",lambda:align_planes(a,patches,max_move_m=.0001)),
    ("pinned vertex conflict",lambda:align_planes(a,patches,max_move_m=.003,pinned_vertices=list(a.data.polygons[top[0]].vertices))),
    ("protected bevel vertex",lambda:bevel_widths(b,[dict(vertices=selected[0],width_m=.001)],protected_vertices=list(selected[0]))),
    ("invalid planar face",lambda:flatten_normals(o,[999999]))]:
    try:fn()
    except ValueError as e:bad.append(dict(test=name,reason=str(e)))
    else:raise AssertionError(name)
n["before"].pop("details");n["after"].pop("details")
print("RESULT",json.dumps(dict(normals=n,plane=p,bevel=bevel,verified_tangent_offsets_m=measured,existing_custom_normals_repeat_pass=True,vertex_group_preserved=True,negative_controls=bad)))

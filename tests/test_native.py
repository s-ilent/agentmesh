"""Functional Blender test for exact native backends. Synthetic fixtures only."""

# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import sys, json, math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bpy, numpy as np
from agentmesh.core import mat, diagnostics, export_glb, uv_triangles
from agentmesh.blender_native import solid_boolean,lod_mesh
from agentmesh.native import boolean_arrays
out=Path(sys.argv[sys.argv.index("--")+1]);out.mkdir(parents=True,exist_ok=True)
bpy.ops.object.select_all(action="SELECT");bpy.ops.object.delete(use_global=False)
body=mat("Body",(.3,.4,.5)); accent=mat("Accent",(.2,.3,.4));cut=mat("Cut",(.5,.4,.3))
def box(name,center,dim,materials):
    bpy.ops.mesh.primitive_cube_add(size=1,location=center)
    o=bpy.context.object;o.name=name;o.dimensions=dim
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    while o.data.uv_layers:o.data.uv_layers.remove(o.data.uv_layers[0])
    for m in materials:o.data.materials.append(m)
    return o
a=box("Housing",(0,0,0),(.18,.10,.02),[body,accent])
for p in a.data.polygons:p.material_index=int(p.normal.z>.9)
c=box("Cutter",(.03,0,0),(.02,.025,.04),[body])
result,br=solid_boolean(a,c,cut_material=cut)
br["mesh"]=diagnostics(result)
br["materials"]={m.name:sum(p.material_index==i for p in result.data.polygons) for i,m in enumerate(result.data.materials)}
assert set(br["materials"])=={"Body","Accent","Cut"}
assert abs(br["volume_m3"]-(.18*.10*.02-.02*.025*.02))<1e-10
assert br["mesh"]["nonmanifold_edges"]==0 and br["mesh"]["degenerate_faces"]==0
assert br["backside_faces"]==br["materials"]["Cut"]>0
assert len(a.data.polygons)==6 and len(c.data.polygons)==6
# Reject post-UV use and empty boolean, no changes to inputs.
u=a.data.uv_layers.new(name="UV0")
try:solid_boolean(a,c)
except ValueError:br["post_uv_rejected"]=True
else:raise AssertionError("UV input accepted")
a.data.uv_layers.remove(u)
c.location.x=1;bpy.context.view_layer.update()
try:solid_boolean(a,c,"INTERSECT")
except (ValueError,RuntimeError):br["empty_rejected"]=True
else:raise AssertionError("empty output accepted")
# Two material/UV charts on a curved, finely triangulated panel.
N=33
v=[(.18*x/(N-1),.10*y/(N-1),.0015*math.sin(2*math.pi*x/(N-1))*math.sin(2*math.pi*y/(N-1))) for y in range(N) for x in range(N)]
faces=[];mi=[]
for y in range(N-1):
    for x in range(N-1):
        i=y*N+x
        faces.extend(((i,i+1,i+1+N),(i,i+1+N,i+N)));mi.extend([int(x>=16)]*2)
me=bpy.data.meshes.new("Panel");me.from_pydata(v,[],faces);me.update()
o=bpy.data.objects.new("Panel",me);bpy.context.collection.objects.link(o)
for m in (body,accent):me.materials.append(m)
for p,i in zip(me.polygons,mi):p.material_index=i;p.use_smooth=True
for k in range(2):
    u=me.uv_layers.new(name=f"UV{k}")
    for p,i in zip(me.polygons,mi):
        for l in p.loop_indices:
            vi=me.loops[l].vertex_index;x=vi%N;y=vi//N
            # Explicit disjoint UV charts on both sets, different orientations.
            s=(x-i*16)/16
            u.data[l].uv=(.025+i*.5+.45*(s if k==0 else 1-s),.025+.95*y/32)
me.uv_layers.active_index=0;me.uv_layers[0].active_render=True
# Use a uniform group across mesh to exercise preservation without overlocking.
vg=o.vertex_groups.new(name="part");vg.add(list(range(len(v))),1,"REPLACE")
lp,lr=lod_mesh(o,ratio=.5,max_error_m=.0002,max_sampled_distance_m=.0002)
assert lr["triangles_after"]<=.65*lr["triangles_before"]
assert len(lp.data.uv_layers)==2 and len(lp.data.materials)==2 and lp.data.has_custom_normals
assert all(len(v.groups)==1 and abs(v.groups[0].weight-1)<1e-6 for v in lp.data.vertices)
# Verify exact per-corner attribute tuples (including source vertex coordinate).
def tuples(obj):
    m=obj.data
    return {(tuple(m.vertices[l.vertex_index].co),p.material_index,tuple(x for u in m.uv_layers for x in u.data[l.index].uv)) for p in m.polygons for l in [m.loops[i] for i in p.loop_indices]}
assert tuples(lp)<=tuples(o)
lr["corner_uv_exact"]=True
# Match actual Blender corner normals by position, material and UVs, not index.
def normmap(obj):
    m=obj.data;d={}
    for p in m.polygons:
        for i in p.loop_indices:
            l=m.loops[i]
            key=(tuple(m.vertices[l.vertex_index].co),p.material_index,tuple(x for u in m.uv_layers for x in u.data[i].uv))
            d.setdefault(key,[]).append(np.array(m.corner_normals[i].vector))
    return d
before,after=normmap(o),normmap(lp)
angle=0
for key,ns in after.items():
    for n in ns:
        angle=max(angle,min(math.degrees(math.acos(np.clip(np.dot(n,old)/(np.linalg.norm(n)*np.linalg.norm(old)),-1,1))) for old in before[key]))
assert angle<.2
lr["max_corner_normal_error_degrees"]=angle
# Verify all 33 samples along both sides of the material/UV seam are retained.
seam=lambda d:{k for k in d if abs(k[0][0]-.09)<1e-7}
assert seam(before)==seam(after) and len(seam(after))==66
lr["seam_corner_keys_retained"]=len(seam(after))
lr["uv0"]=uv_triangles(lp,"UV0");lr["uv1"]=uv_triangles(lp,"UV1")
export_glb([lp],out/"lod.glb")
report={"blender":bpy.app.version_string,"boolean":br,"lod":lr}
(out/"native_metrics.json").write_text(json.dumps(report,indent=2))
print("NATIVE_PASS",json.dumps({**br,**{k:v for k,v in lr.items() if k not in ("uv0","uv1")}}))

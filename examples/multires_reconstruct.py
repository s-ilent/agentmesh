"""Recover donor surface detail on editable Blender Multires levels.

Use the donor and editable quad result from the CurioMesh organic workflow.
No new remeshing or sculpting algorithm: original Blender modifiers and reshape.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import bpy
import bmesh
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

p=argparse.ArgumentParser(description=__doc__)
p.add_argument("out",type=Path)
p.add_argument("--donor",default="Organic donor")
p.add_argument("--base",default="Organic donor_Retopo")
p.add_argument("--levels",type=int,choices=(1,2,3),default=2)
a=p.parse_args(sys.argv[sys.argv.index("--")+1:])
out=a.out.resolve()
out.mkdir(parents=True,exist_ok=False)
donor=bpy.data.objects[a.donor]
base=bpy.data.objects[a.base]
assert donor.type==base.type=="MESH" and not base.modifiers
assert all(len(f.vertices)==4 for f in base.data.polygons)

def select(*objs,active):
    for o in bpy.context.view_layer.objects:o.select_set(False)
    for o in objs:
        o.hide_set(False)
        o.select_set(True)
    bpy.context.view_layer.objects.active=active

def mesh_arrays(mesh,matrix):
    v=np.array([tuple(matrix@x.co) for x in mesh.vertices],np.float64)
    faces=[tuple(f.vertices) for f in mesh.polygons]
    return v,faces

def evaluated(o):
    bpy.context.view_layer.update()
    ev=o.evaluated_get(bpy.context.evaluated_depsgraph_get())
    m=ev.to_mesh()
    try:return mesh_arrays(m,ev.matrix_world)
    finally:ev.to_mesh_clear()

def fingerprint(o):
    v,f=mesh_arrays(o.data,o.matrix_world)
    return hashlib.sha256(v.tobytes()+repr(f).encode()).hexdigest()

def check(v,f):
    bm=bmesh.new()
    try:
        verts=[bm.verts.new(co) for co in v]
        for face in f:bm.faces.new([verts[i] for i in face])
        assert all(e.is_manifold for e in bm.edges)
        assert all(face.calc_area()>1e-14 for face in bm.faces)
        return {"vertices":len(v),"faces":len(f),"nonmanifold_edges":0,"degenerate_faces":0}
    finally:bm.free()

def distances(v,f,w,g):
    tree=BVHTree.FromPolygons(w.tolist(),g,all_triangles=False)
    pts=list(v)+[v[list(face)].mean(axis=0) for face in f]
    d=np.array([tree.find_nearest(Vector(p))[3] for p in pts])
    return {"samples":len(pts),"rms_m":float(np.sqrt(np.mean(d*d))),
            "p95_m":float(np.quantile(d,.95)),"max_m":float(d.max())}

def metrics(v,f):
    return {"donor_to_candidate":distances(dv,df,v,f),
            "candidate_to_donor":distances(v,f,dv,df)}

donor_hash,base_hash=fingerprint(donor),fingerprint(base)
dv,df=mesh_arrays(donor.data,donor.matrix_world)
bv,bf=mesh_arrays(base.data,base.matrix_world)
# Preserve original quad and donor objects. The reconstruction has its own mesh.
sculpt=base.copy()
sculpt.data=base.data.copy()
sculpt.name="Editable reconstructed sculpt"
bpy.context.collection.objects.link(sculpt)
select(sculpt,active=sculpt)
mod=sculpt.modifiers.new("Editable detail levels","MULTIRES")
for _ in range(a.levels):
    assert bpy.ops.object.multires_subdivide(modifier=mod.name,mode="CATMULL_CLARK")=={"FINISHED"}
mod.levels=mod.sculpt_levels=mod.render_levels=a.levels
sv,sf=evaluated(sculpt)
assert len(sf)==len(bf)*4**a.levels
before=metrics(sv,sf)
# Make the exact evaluated multires topology, not an independently remeshed donor.
deps=bpy.context.evaluated_depsgraph_get()
mesh=bpy.data.meshes.new_from_object(sculpt.evaluated_get(deps),depsgraph=deps)
target=bpy.data.objects.new("Projection intermediate",mesh)
bpy.context.collection.objects.link(target)
target.matrix_world=sculpt.matrix_world.copy()
assert mesh_arrays(target.data,target.matrix_world)[1]==sf
# Use nearest-surface projection for this single closed static donor.
# Reject if the projected mesh degenerates or fails the measured error gate.
donor.hide_set(False)
select(target,active=target)
wrap=target.modifiers.new("Recover donor surface","SHRINKWRAP")
wrap.target=donor
wrap.wrap_method="NEAREST_SURFACEPOINT"
wrap.wrap_mode="ON_SURFACE"
wrap.offset=0
assert bpy.ops.object.modifier_apply(modifier=wrap.name)=={"FINISHED"}
tv,tf=mesh_arrays(target.data,target.matrix_world)
assert tf==sf
check(tv,tf)
select(target,sculpt,active=sculpt)
assert bpy.ops.object.multires_reshape(modifier=mod.name)=={"FINISHED"}
rv,rf=evaluated(sculpt)
assert rf==sf
assert np.max(np.linalg.norm(rv-tv,axis=1))<1e-5
topology=check(rv,rf)
after=metrics(rv,rf)
assert after["donor_to_candidate"]["rms_m"]<before["donor_to_candidate"]["rms_m"]*.8,(before,after)
assert after["candidate_to_donor"]["rms_m"]<before["candidate_to_donor"]["rms_m"]*.8,(before,after)
assert fingerprint(donor)==donor_hash and fingerprint(base)==base_hash
assert fingerprint(sculpt)==base_hash,"Base cage changed"
# No baked material or donor colors are transferred by reshape.
mat=bpy.data.materials.new("Neutral sculpt review")
mat.diffuse_color=(.48,.34,.24,1)
mat.use_nodes=True
mat.node_tree.nodes.get("Principled BSDF").inputs["Base Color"].default_value=mat.diffuse_color
mat.node_tree.nodes.get("Principled BSDF").inputs["Roughness"].default_value=.42
sculpt.data.materials.clear()
sculpt.data.materials.append(mat)
for face in sculpt.data.polygons:face.use_smooth=True
bpy.data.objects.remove(target,do_unlink=True)
for o in bpy.context.scene.objects:
    if o.type=="MESH" and o!=sculpt:
        o.hide_render=True
        o.hide_set(True)
sculpt.hide_render=False
sculpt.hide_set(False)
center=Vector((rv.min(axis=0)+rv.max(axis=0))/2)
span=float(np.ptp(rv,axis=0).max())
scene=bpy.context.scene
scene.render.engine="CYCLES"
scene.cycles.device="CPU"
scene.cycles.samples=24
scene.render.resolution_x=640
scene.render.resolution_y=480
scene.render.resolution_percentage=100
scene.world.color=(.25,.25,.25)
bpy.ops.object.camera_add(location=center+Vector((1.15,-1.65,1.0))*span)
cam=bpy.context.object
cam.rotation_euler=(center-cam.location).to_track_quat("-Z","Y").to_euler()
cam.data.type="ORTHO"
cam.data.ortho_scale=span*1.35
scene.camera=cam
for delta,energy in [((-.8,-1.2,1.5),35),((1.0,.6,.7),20)]:
    bpy.ops.object.light_add(type="AREA",location=center+Vector(delta)*span)
    light=bpy.context.object
    light.rotation_euler=(center-light.location).to_track_quat("-Z","Y").to_euler()
    light.data.energy=energy
    light.data.shape="DISK"
    light.data.size=span
scene.render.image_settings.file_format="PNG"
scene.render.filepath=str(out/"reconstructed.png")
select(sculpt,active=sculpt)
bpy.ops.wm.save_as_mainfile(filepath=str(out/"sculpt.blend"))
bpy.ops.render.render(write_still=True)
# Reopen saved blend to verify actual stored multires displacement, including
# toggling between the base cage and restored highest level.
bpy.ops.wm.open_mainfile(filepath=str(out/"sculpt.blend"))
sculpt=bpy.data.objects["Editable reconstructed sculpt"]
mod=sculpt.modifiers.get("Editable detail levels")
assert mod and mod.total_levels==a.levels
mod.levels=0
low,lf=evaluated(sculpt)
assert lf==bf and np.allclose(low,bv,rtol=0,atol=1e-7)
mod.levels=a.levels
reopened,reopened_faces=evaluated(sculpt)
assert reopened_faces==rf and np.allclose(reopened,rv,rtol=0,atol=1e-7)
select(sculpt,active=sculpt)
assert bpy.ops.export_scene.gltf(filepath=str(out/"sculpt.glb"),export_format="GLB",use_selection=True,export_apply=True)=={"FINISHED"}
bpy.ops.wm.read_factory_settings(use_empty=True)
assert bpy.ops.import_scene.gltf(filepath=str(out/"sculpt.glb"))=={"FINISHED"}
imported=[o for o in bpy.context.scene.objects if o.type=="MESH"]
assert len(imported)==1
iv,iff=mesh_arrays(imported[0].data,imported[0].matrix_world)
assert len(iff)==len(rf)*2 and np.allclose(iv.min(axis=0),rv.min(axis=0),atol=1e-6) and np.allclose(iv.max(axis=0),rv.max(axis=0),atol=1e-6)
report={"blender":bpy.app.version_string,"base_quads":len(bf),"levels":a.levels,
        "base_vertices":len(bv),"reconstructed":topology,"before":before,"after":after,
        "source_and_base_preserved":True,"saved_multires_reopened":True,
        "exported_triangles":len(iff),"projection":"Blender nearest surface point"}
(out/"report.json").write_text(json.dumps(report,indent=2)+"\n")
print(json.dumps(report,indent=2),flush=True)

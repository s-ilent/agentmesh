"""Qualify upstream weight inpainting on an offset shell of an authored skinned hand.

The shell is derived from the public RobotExpressive hand, not a separately
authored garment. Its variable clearance deliberately exercises rejected matches.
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

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from specialists.fitting.weights.robust_weights_blender import load,arrays,source_weights,solve,apply
# Legacy AgentMesh imports must resolve to the same implementation.
from agentmesh.robust_weights_blender import load as legacy_entry
assert legacy_entry is load

p=argparse.ArgumentParser(description=__doc__)
p.add_argument("runtime",type=Path)
p.add_argument("asset",type=Path)
p.add_argument("out",type=Path)
p.add_argument("--smooth-steps",type=int,default=10)
p.add_argument("--distance-fraction",type=float,default=.014)
p.add_argument("--angle",type=float,default=80.)
a=p.parse_args(sys.argv[sys.argv.index("--")+1:])
a.out.mkdir(parents=True,exist_ok=False)
api=load(a.runtime)
bpy.ops.wm.read_factory_settings(use_empty=True)
assert bpy.ops.import_scene.gltf(filepath=str(a.asset.resolve()))=={"FINISHED"}
src=bpy.data.objects["Hand.R"]
rig=next(m.object for m in src.modifiers if m.type=="ARMATURE")
rig.data.pose_position="REST"
bpy.context.view_layer.update()
v,f,n,e=arrays(src)
names,w=source_weights(src,rig)
span=float(np.ptp(v,axis=0).max())
source_hash=hashlib.sha256(v.tobytes()+f.tobytes()+w.tobytes()).hexdigest()
# Build a welded garment-pattern working copy from the actual hand surface.
mesh=bpy.data.meshes.new("Hand shell pattern")
mesh.from_pydata(v.tolist(),[],f.tolist())
mesh.update()
bm=bmesh.new()
bm.from_mesh(mesh)
bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=span*1e-6)
bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
bm.to_mesh(mesh)
bm.free()
mesh.update()
dst=bpy.data.objects.new("Offset glove shell",mesh)
bpy.context.collection.objects.link(dst)
for ob in bpy.context.selected_objects:ob.select_set(False)
dst.select_set(True);bpy.context.view_layer.objects.active=dst
mod=dst.modifiers.new("Refine shell","SUBSURF")
mod.subdivision_type="SIMPLE";mod.levels=1
assert bpy.ops.object.modifier_apply(modifier=mod.name)=={"FINISHED"}
mod=dst.modifiers.new("Triangulate shell","TRIANGULATE")
assert bpy.ops.object.modifier_apply(modifier=mod.name)=={"FINISHED"}
mesh=dst.data
q,g,m,edges=arrays(dst)
# Variable gap on a compact patch, with nearby low-clearance anchors.
center=(q.min(axis=0)+q.max(axis=0))/2
r=np.linalg.norm(q-center,axis=1)/span
profile=np.exp(-(r/.18)**2)
offset=span*(.003+.030*profile)
for i,vert in enumerate(mesh.vertices):vert.co+=Vector(m[i]*offset[i])
mesh.update()
bpy.context.view_layer.update()
q,g,m,edges=arrays(dst)
assert np.all(np.linalg.norm(np.cross(q[g[:,1]]-q[g[:,0]],q[g[:,2]]-q[g[:,0]]),axis=1)>1e-12)
neutral=q.copy()
# The baseline intentionally accepts all nearest matches; same influence cap.
allmatch,baseline=api.find_matches_closest_surface(v,f,n,q,m,w,(span*10)**2,180.,True)
assert allmatch.all()
bnames,robust,info=solve(api,src,dst,rig,distance=span*a.distance_fraction,angle=a.angle,smooth_steps=a.smooth_steps,max_influences=4)
assert bnames==names
matched=info["matched"]
print("MATCHES",int(matched.sum()),len(matched),flush=True)
assert 0<matched.sum()<len(matched)
assert np.isfinite(robust).all() and np.max(np.abs(robust.sum(axis=1)-1))<1e-6
assert np.count_nonzero(robust>1e-8,axis=1).max()<=4
assert np.ptp(robust[~matched],axis=0).max()>.01,"Inpaint must recover nonconstant weights"
def limit(w):
    w=np.maximum(w,0)
    rows=np.arange(len(w))[:,None]
    w[rows,np.argsort(-w,axis=1)[:,4:]]=0
    return w/w.sum(axis=1,keepdims=True)
baseline=limit(baseline.copy())
def rough(w):
    return np.linalg.norm(w[edges[:,0]]-w[edges[:,1]],axis=1)
affected=np.any(~matched[edges],axis=1)
assert affected.any()
base_j,rob_j=rough(baseline)[affected],rough(robust)[affected]
# Record, rather than assume, smoother weights and posed edge strain.
comparison=dst.copy();comparison.data=dst.data.copy()
comparison.name="Nearest weight shell"
bpy.context.collection.objects.link(comparison)
apply(comparison,rig,names,baseline)
apply(dst,rig,names,robust)
assert np.array_equal(arrays(dst)[0],neutral)
assert hashlib.sha256(v.tobytes()+f.tobytes()+w.tobytes()).hexdigest()==source_hash
# Save native output diagnostic as a point attribute for inspection.
attr=dst.data.attributes.new("RWT matched","FLOAT","POINT")
attr.data.foreach_set("value",matched.astype(np.float32))
def pose_vertices(o):
    ev=o.evaluated_get(bpy.context.evaluated_depsgraph_get())
    me=ev.to_mesh()
    try:return np.array([tuple(ev.matrix_world@v.co) for v in me.vertices])
    finally:ev.to_mesh_clear()
rest_len=np.linalg.norm(neutral[edges[:,0]]-neutral[edges[:,1]],axis=1)
assert rest_len.min()>1e-8
def strain(o):
    p=pose_vertices(o)
    s=np.abs(np.linalg.norm(p[edges[:,0]]-p[edges[:,1]],axis=1)/rest_len-1)
    assert np.isfinite(s).all()
    return {"p95":float(np.quantile(s[affected],.95)),"max":float(s[affected].max())}
ad=rig.animation_data
tracks=list(ad.nla_tracks)
saved=[(t.mute,t.is_solo) for t in tracks]
for t in tracks:t.is_solo=False
rig.data.pose_position="POSE"
poses=[]
for track in sorted([t for t in tracks if t.strips and any(s.action for s in t.strips)],key=lambda t:(not any(k in t.name.lower() for k in ("wave","punch","dance")),t.name))[:3]:
    for t in tracks:t.mute=t!=track
    strip=track.strips[0]
    bones=[]
    for frac in (.25,.7):
        bpy.context.scene.frame_set(round(strip.frame_start+frac*(strip.frame_end-strip.frame_start)))
        bpy.context.view_layer.update()
        bones.append(np.array([np.array(b.matrix) for b in rig.evaluated_get(bpy.context.evaluated_depsgraph_get()).pose.bones]))
        poses.append({"clip":track.name,"frame":bpy.context.scene.frame_current,"nearest":strain(comparison),"inpainted":strain(dst)})
    assert np.max(np.abs(bones[0]-bones[1]))>1e-5
assert len(poses)==6
for t,(mute,solo) in zip(tracks,saved):t.mute=mute;t.is_solo=solo
rig.data.pose_position="REST"
bpy.context.view_layer.update()
vv,ff,_,_=arrays(src);_,ww=source_weights(src,rig)
assert hashlib.sha256(vv.tobytes()+ff.tobytes()+ww.tobytes()).hexdigest()==source_hash
# Save both receivers and source rig, with baseline hidden.
comparison.hide_render=True;comparison.hide_set(True)
for o in bpy.context.scene.objects:
    if o.type=="MESH" and o!=dst:o.hide_render=True;o.hide_set(True)
dst.hide_set(False);dst.hide_render=False
for o in bpy.context.selected_objects:o.select_set(False)
dst.select_set(True);rig.select_set(True);bpy.context.view_layer.objects.active=rig
rig.data.pose_position="POSE"
bpy.context.view_layer.update()
bpy.ops.wm.save_as_mainfile(filepath=str(a.out/"shell.blend"))
assert bpy.ops.export_scene.gltf(filepath=str(a.out/"shell.glb"),export_format="GLB",use_selection=True,export_apply=False,export_skins=True,export_animations=True)=={"FINISHED"}
import struct
b=(a.out/"shell.glb").read_bytes()
n,kind=struct.unpack_from("<I4s",b,12);assert kind==b"JSON"
doc=json.loads(b[20:20+n]);assert doc.get("skins")
bl,kind=struct.unpack_from("<I4s",b,20+n);assert kind==bytes((66,73,78,0))
buf=b[28+n:28+n+bl]
def acc(i):
    ac=doc["accessors"][i];view=doc["bufferViews"][ac["bufferView"]]
    dtype=np.dtype({5121:"u1",5123:"<u2",5125:"<u4",5126:"<f4"}[ac["componentType"]])
    count={"SCALAR":1,"VEC2":2,"VEC3":3,"VEC4":4}[ac["type"]]
    x=np.ndarray((ac["count"],count),dtype,buffer=buf,offset=view.get("byteOffset",0)+ac.get("byteOffset",0),
        strides=(view.get("byteStride",dtype.itemsize*count),dtype.itemsize))
    return x.astype(np.float64)/np.iinfo(dtype).max if ac.get("normalized") else x
exported=[]
for mesh in doc["meshes"]:
    for prim in mesh["primitives"]:
        attrs=prim["attributes"]
        assert "WEIGHTS_0" in attrs and "JOINTS_0" in attrs and "WEIGHTS_1" not in attrs
        x=acc(attrs["WEIGHTS_0"])
        assert np.isfinite(x).all() and np.max(np.abs(x.sum(axis=1)-1))<1e-5
        exported.append({"vertices":len(x),"max_influences":int(np.count_nonzero(x>1e-7,axis=1).max()),"sum_error":float(np.max(np.abs(x.sum(axis=1)-1)))})
assert exported
animation_names=[x.get("name","") for x in doc.get("animations",[])]
assert len(animation_names)>=3,animation_names
bpy.ops.wm.read_factory_settings(use_empty=True)
assert bpy.ops.import_scene.gltf(filepath=str(a.out/"shell.glb"))=={"FINISHED"}
reimported=[o for o in bpy.context.scene.objects if o.type=="MESH" and any(m.type=="ARMATURE" for m in o.modifiers)]
assert len(reimported)==1
imported=reimported[0]
ri=next(m.object for m in imported.modifiers if m.type=="ARMATURE")
_,imported_weights=source_weights(imported,ri)
assert np.count_nonzero(imported_weights>1e-7,axis=1).max()<=4
report={"source_sha256":hashlib.sha256(a.asset.read_bytes()).hexdigest(),"blender":bpy.app.version_string,
        "source_vertices":len(v),"shell_vertices":len(q),"shell_triangles":len(g),
        "components":len(set(info["labels"].tolist())),"matched":int(matched.sum()),"inpainted":int((~matched).sum()),
        "anchor_error":info["anchor_error"],"distance_fraction":a.distance_fraction,"angle_degrees":a.angle,"smooth_steps":a.smooth_steps,
        "affected_edge_weight_delta":{"nearest_mean":float(base_j.mean()),"inpainted_mean":float(rob_j.mean()),
            "nearest_p95":float(np.quantile(base_j,.95)),"inpainted_p95":float(np.quantile(rob_j,.95))},
        "max_discarded_weight":float(info["discarded"].max()),"poses":poses,"exported":exported,
        "source_preserved":True,"shell_geometry_preserved":True,"glb_reimported":True,"animation_names":animation_names}
(a.out/"report.json").write_text(json.dumps(report,indent=2)+"\n")
print(json.dumps(report,indent=2),flush=True)

"""Transfer existing character attributes to genuinely different topology.

Use real RobotExpressive Head and hands, or supply an aligned receiver in a
loaded blend with --source NAME --receiver NAME (one pair).
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from specialists.fitting.weights.attribute_transfer_blender import transfer,coordinates
# Legacy AgentMesh imports must resolve to the same implementation.
from agentmesh.attribute_transfer_blender import transfer as legacy_entry
assert legacy_entry is transfer

p=argparse.ArgumentParser(description=__doc__)
p.add_argument("asset",type=Path)
p.add_argument("out",type=Path)
p.add_argument("--ratio",type=float,default=.85)
p.add_argument("--max-influences",type=int,default=4)
p.add_argument("--source")
p.add_argument("--receiver")
p.add_argument("--distance-fraction",type=float,default=.04)
a=p.parse_args(sys.argv[sys.argv.index("--")+1:])
assert 0<a.ratio<1 and a.distance_fraction>0
assert bool(a.source)==bool(a.receiver)
out=a.out.resolve()
out.mkdir(parents=True,exist_ok=False)
filehash=hashlib.sha256(a.asset.read_bytes()).hexdigest()
if a.asset.suffix.lower()==".blend":
    bpy.ops.wm.open_mainfile(filepath=str(a.asset.resolve()))
else:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    assert bpy.ops.import_scene.gltf(filepath=str(a.asset.resolve()))=={"FINISHED"}
scene=bpy.context.scene
sources=[bpy.data.objects[a.source]] if a.source else [bpy.data.objects[n] for n in ("Head","Hand.R","Hand.L")]
rigs=list({m.object for o in sources for m in o.modifiers if m.type=="ARMATURE"}|{o.parent for o in sources if o.parent_type=="BONE" and o.parent and o.parent.type=="ARMATURE"})
assert len(rigs)==1
rig=rigs[0]
rig.data.pose_position="REST"
ad=rig.animation_data
tracks=list(ad.nla_tracks) if ad else []
saved=[(t.mute,t.is_solo) for t in tracks]
for t in tracks:t.is_solo=False;t.mute=True
def keys(o):
    return list(o.data.shape_keys.key_blocks)[1:] if o.data.shape_keys else []
for o in sources:
    for k in keys(o):k.value=0
bpy.context.view_layer.update()
def select(o):
    for ob in bpy.context.view_layer.objects:ob.select_set(False)
    o.hide_set(False);o.select_set(True)
    bpy.context.view_layer.objects.active=o
def fingerprint(o):
    h=hashlib.sha256(coordinates(o.data.vertices).tobytes()+repr([tuple(f.vertices) for f in o.data.polygons]).encode())
    for v in o.data.vertices:h.update(repr([(g.group,g.weight) for g in v.groups]).encode())
    for k in keys(o):h.update(k.name.encode()+coordinates(k.data).tobytes())
    for uv in o.data.uv_layers:
        b=np.empty(len(uv.data)*2,np.float32);uv.data.foreach_get("uv",b);h.update(b.tobytes())
    return h.hexdigest()
def geometry(o):
    ev=o.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh=ev.to_mesh()
    try:return np.array([tuple(ev.matrix_world@v.co) for v in mesh.vertices]),[tuple(f.vertices) for f in mesh.polygons]
    finally:ev.to_mesh_clear()
def distance(v,w,g):
    tree=BVHTree.FromPolygons(w.tolist(),g,all_triangles=False)
    return np.array([tree.find_nearest(Vector(p))[3] for p in v])
def error(src,dst,span):
    v,f=geometry(src);w,g=geometry(dst)
    p=np.concatenate((v,np.array([v[list(t)].mean(axis=0) for t in f])))
    q=np.concatenate((w,np.array([w[list(t)].mean(axis=0) for t in g])))
    d=np.concatenate((distance(p,w,g),distance(q,v,f)))/span
    return {"rms_fraction":float(np.sqrt(np.mean(d*d))),"p95_fraction":float(np.quantile(d,.95)),"max_fraction":float(d.max())}
pairs=[]
rows=[]
for src in sources:
    source_hash=fingerprint(src)
    v,f=geometry(src)
    span=float(np.ptp(v,axis=0).max())
    if a.receiver:
        original=bpy.data.objects[a.receiver]
        assert original!=src and original.parent==src.parent and original.parent_type==src.parent_type and original.parent_bone==src.parent_bone
        assert not original.modifiers and not original.data.shape_keys
        dst=original.copy();dst.data=original.data.copy()
        bpy.context.collection.objects.link(dst)
        original.hide_render=True;original.hide_set(True)
    else:
        dst=src.copy();dst.data=src.data.copy()
        bpy.context.collection.objects.link(dst)
        for m in list(dst.modifiers):dst.modifiers.remove(m)
        if dst.data.shape_keys:dst.shape_key_clear()
        dst.animation_data_clear()
        for g in list(dst.vertex_groups):dst.vertex_groups.remove(g)
        select(dst)
        dec=dst.modifiers.new("Independent collapse topology","DECIMATE")
        dec.decimate_type="COLLAPSE";dec.ratio=a.ratio
        assert bpy.ops.object.modifier_apply(modifier=dec.name)=={"FINISHED"}
        assert len(dst.data.vertices)<len(src.data.vertices)
    dst.name=src.name+"_transferred"
    # Verify topology, neutral positions and UVs survive the transfer itself.
    neutral=coordinates(dst.data.vertices).copy()
    faces=[tuple(f.vertices) for f in dst.data.polygons]
    assert len(neutral)!=len(src.data.vertices) or faces!=[tuple(f.vertices) for f in src.data.polygons]
    uv_before=[np.array([tuple(l.uv) for l in uv.data]) for uv in dst.data.uv_layers]
    mats=[m.name for m in dst.data.materials]
    bpy.context.view_layer.update()
    print("TRANSFER",src.name, "span",span,"matrix_error",float(np.max(np.abs(np.asarray(src.matrix_world)-np.asarray(dst.matrix_world)))),"vertices",len(src.data.vertices),len(dst.data.vertices),flush=True)
    result=transfer(src,dst,max_distance=span*a.distance_fraction,max_influences=a.max_influences)
    assert np.array_equal(neutral,coordinates(dst.data.vertices))
    assert faces==[tuple(f.vertices) for f in dst.data.polygons]
    assert len(uv_before)==len(dst.data.uv_layers)
    assert all(np.array_equal(x,np.array([tuple(l.uv) for l in uv.data])) for x,uv in zip(uv_before,dst.data.uv_layers))
    assert mats==[m.name for m in dst.data.materials]
    assert fingerprint(src)==source_hash
    if "weights" in result:
        deform={b.name for b in rig.data.bones if b.use_deform}
        weights=[[g.weight for g in v.groups if dst.vertex_groups[g.group].name in deform and g.weight>0] for v in dst.data.vertices]
        assert all(abs(sum(w)-1)<1e-6 and 1<=len(w)<=a.max_influences for w in weights)
    assert all(s["moving_vertices"]>0 for s in result["shapes"])
    pairs.append((src,dst,span,source_hash))
    rows.append({"source":src.name,"receiver":dst.name,"source_vertices":len(src.data.vertices),"receiver_vertices":len(dst.data.vertices),"source_faces":len(src.data.polygons),"receiver_faces":len(faces),"receiver_neutral_preserved":True,**result})
def check(label):
    bpy.context.view_layer.update()
    metrics={src.name:error(src,dst,span) for src,dst,span,_ in pairs}
    # A local per-part gate, rather than hiding finger or facial errors
    # inside the bounding box of the entire character.
    assert all(x["p95_fraction"]<.04 and x["max_fraction"]<.14 for x in metrics.values()),(label,metrics)
    return {"label":label,"parts":metrics}
checks=[check("rest")]
morph_names=sorted({k.name for src,_,_,_ in pairs for k in keys(src)})
for name in morph_names+["MIX"]:
    for src,dst,_,_ in pairs:
        for o in (src,dst):
            for key in keys(o):key.value=.35 if name=="MIX" else float(key.name==name)
    checks.append(check(name))
for src,dst,_,_ in pairs:
    for o in (src,dst):
        for k in keys(o):k.value=0
rig.data.pose_position="POSE"
selected=sorted([t for t in tracks if t.strips and any(s.action for s in t.strips)],key=lambda t:(not any(n in t.name.lower() for n in ("wave","walk","dance")),t.name))[:3]
assert selected,"Use actual authored animation clips"
for track in selected:
    for t in tracks:t.mute=t!=track
    strip=track.strips[0];bones=[]
    for fraction in (.25,.7):
        scene.frame_set(round(strip.frame_start+fraction*(strip.frame_end-strip.frame_start)))
        checks.append(check(track.name+" @ "+str(scene.frame_current)))
        bones.append(np.array([np.array(b.matrix) for b in rig.evaluated_get(bpy.context.evaluated_depsgraph_get()).pose.bones]))
    assert np.max(np.abs(bones[0]-bones[1]))>1e-5
    for src,dst,_,_ in pairs:
        for o in (src,dst):
            for k in keys(o):k.value=.35
    checks.append(check(track.name+" mixed morphs"))
    for src,dst,_,_ in pairs:
        for o in (src,dst):
            for k in keys(o):k.value=0
for t,(mute,solo) in zip(tracks,saved):t.mute=mute;t.is_solo=solo
scene.frame_set(0)
for src,dst,span,source_hash in pairs:
    assert fingerprint(src)==source_hash
    src.hide_render=True;src.hide_set(True)
    dst.hide_render=False;dst.hide_set(False)
# Preserve remaining character parts; avoid Blender's generated bone-shape meshes.
export=[o for o in scene.objects if o.type=="MESH" and not o.hide_get() and (o.parent_type=="BONE" or any(m.type=="ARMATURE" for m in o.modifiers))]
for o in bpy.context.view_layer.objects:o.select_set(False)
for o in export+[rig]:o.select_set(True)
bpy.context.view_layer.objects.active=rig
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(out/"transferred.blend"))
assert bpy.ops.export_scene.gltf(filepath=str(out/"transferred.glb"),export_format="GLB",use_selection=True,
    export_apply=False,export_skins=True,export_morph=True,export_animations=True)=={"FINISHED"}
import struct
b=(out/"transferred.glb").read_bytes()
n,kind=struct.unpack_from("<I4s",b,12);assert kind==b"JSON"
d=json.loads(b[20:20+n])
assert d.get("skins") and d.get("animations")
prims=[p for m in d["meshes"] for p in m["primitives"]]
skins=[p for p in prims if "WEIGHTS_0" in p["attributes"]]
assert skins
bl,kind=struct.unpack_from("<I4s",b,20+n);assert kind==bytes((66,73,78,0))
buf=b[28+n:28+n+bl]
def accessor(i):
    ac=d["accessors"][i];view=d["bufferViews"][ac["bufferView"]]
    dtype=np.dtype({5121:"u1",5123:"<u2",5125:"<u4",5126:"<f4"}[ac["componentType"]])
    count={"SCALAR":1,"VEC2":2,"VEC3":3,"VEC4":4}[ac["type"]]
    x=np.ndarray((ac["count"],count),dtype,buffer=buf,offset=view.get("byteOffset",0)+ac.get("byteOffset",0),
        strides=(view.get("byteStride",dtype.itemsize*count),dtype.itemsize))
    return x.astype(np.float64)/np.iinfo(dtype).max if ac.get("normalized") else x
weight_rows=[]
for prim in skins:
    attrs=prim["attributes"]
    w=np.concatenate([accessor(attrs[k]) for k in sorted(attrs) if k.startswith("WEIGHTS_")],axis=1)
    assert np.isfinite(w).all() and np.min(w)>=0 and np.max(np.abs(w.sum(axis=1)-1))<1e-5
    assert np.count_nonzero(w>1e-7,axis=1).max()<=4
    weight_rows.append({"vertices":len(w),"max_influences":int(np.count_nonzero(w>1e-7,axis=1).max()),"max_sum_error":float(np.max(np.abs(w.sum(axis=1)-1)))})
assert set(morph_names)<=set(k for m in d["meshes"] for k in m.get("extras",{}).get("targetNames",[]))
bpy.ops.wm.read_factory_settings(use_empty=True)
assert bpy.ops.import_scene.gltf(filepath=str(out/"transferred.glb"))=={"FINISHED"}
assert set(morph_names)<=set(k.name for o in bpy.context.scene.objects if o.type=="MESH" for k in keys(o))
assert hashlib.sha256(a.asset.read_bytes()).hexdigest()==filehash
report={"source_sha256":filehash,"blender":bpy.app.version_string,"ratio":a.ratio,"parts":rows,"checks":checks,
    "exported_skin_weights":weight_rows,"animation_names":[x.get("name","") for x in d["animations"]],
    "morph_names":morph_names,"source_preserved":True,"glb_reimported":True}
(out/"report.json").write_text(json.dumps(report,indent=2)+"\n")
print(json.dumps(report,indent=2),flush=True)

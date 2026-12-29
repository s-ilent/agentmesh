"""Refine real rigged, relative-morph meshes using native Blender subdivision.

Simple subdivision (not smoothing or arbitrary retopology) is evaluated
independently on the basis and each authored shape, with the same topology.
Interpolate weights with Blender Data Transfer on a dense rest-surface donor.
Keep the rig, actions and source meshes.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import bpy
import numpy as np

p=argparse.ArgumentParser(description=__doc__)
p.add_argument("asset",type=Path)
p.add_argument("out",type=Path)
p.add_argument("--levels",type=int,choices=(1,2),default=1)
a=p.parse_args(sys.argv[sys.argv.index("--")+1:])
out=a.out.resolve()
out.mkdir(parents=True,exist_ok=False)
bpy.ops.wm.read_factory_settings(use_empty=True)
assert bpy.ops.import_scene.gltf(filepath=str(a.asset.resolve()))=={"FINISHED"}
scene=bpy.context.scene
sources=[o for o in scene.objects if o.type=="MESH" and (o.parent_type=="BONE" or any(m.type=="ARMATURE" for m in o.modifiers) or o.data.shape_keys)]
rigs=list({m.object for o in sources for m in o.modifiers if m.type=="ARMATURE"})
assert sources and len(rigs)==1
rig=rigs[0]
assert rig and rig.type=="ARMATURE"
assert any(o.data.shape_keys and len(o.data.shape_keys.key_blocks)>1 for o in sources)
print("SOURCE_OBJECTS",[(o.name,len(o.data.vertices),o.parent_type,[m.type for m in o.modifiers], [k.name for k in o.data.shape_keys.key_blocks] if o.data.shape_keys else []) for o in sources],flush=True)
def select(o):
    for item in bpy.context.view_layer.objects:item.select_set(False)
    o.hide_set(False);o.select_set(True)
    bpy.context.view_layer.objects.active=o
def coords(data):
    buf=np.empty(len(data)*3,np.float32);data.foreach_get("co",buf)
    return buf.reshape(-1,3)
def topology(m):
    return [tuple(f.vertices) for f in m.polygons]
def source_signature(o):
    m=o.data
    keys=m.shape_keys
    h=hashlib.sha256(coords(m.vertices).tobytes()+repr(topology(m)).encode())
    for v in m.vertices:
        h.update(repr([(g.group,g.weight) for g in v.groups]).encode())
    for uv in m.uv_layers:
        u=np.empty(len(uv.data)*2,np.float32);uv.data.foreach_get("uv",u);h.update(u.tobytes())
    if keys:
        for key in keys.key_blocks:h.update(key.name.encode()+coords(key.data).tobytes())
    return h.hexdigest()
def add_sub(o):
    m=o.modifiers.new("Simple refinement","SUBSURF")
    m.subdivision_type="SIMPLE"
    m.levels=m.render_levels=a.levels
    m.uv_smooth="NONE"
    return m
def bake_shape(src,positions,name):
    o=src.copy();o.data=src.data.copy()
    o.name=name
    bpy.context.collection.objects.link(o)
    for m in list(o.modifiers):o.modifiers.remove(m)
    if o.data.shape_keys:o.shape_key_clear()
    o.animation_data_clear()
    o.data.vertices.foreach_set("co",positions.ravel())
    o.data.update()
    select(o)
    mod=add_sub(o)
    assert bpy.ops.object.modifier_apply(modifier=mod.name)=={"FINISHED"}
    return o
def weights(o):
    names={b.name for b in rig.data.bones if b.use_deform}
    group_ids={g.index for g in o.vertex_groups if g.name in names}
    w=np.array([sum(g.weight for g in v.groups if g.group in group_ids) for v in o.data.vertices])
    assert np.isfinite(w).all() and w.min()>.99 and w.max()<1.01,(o.name,w.min(),w.max())
    return {"min":float(w.min()),"max":float(w.max()),"max_influences":max(sum(g.weight>1e-7 and g.group in group_ids for g in v.groups) for v in o.data.vertices)}
def transfer_weights(src,dst):
    # Simple subdivision alone does not reliably normalize sparse groups:
    # interpolate the original weights on the rest surface with Blender's
    # native data transfer, rather than accepting overweight new vertices.
    donor=src.copy()
    donor.data=src.data.copy()
    bpy.context.collection.objects.link(donor)
    for m in list(donor.modifiers):donor.modifiers.remove(m)
    if donor.data.shape_keys:donor.shape_key_clear()
    donor.animation_data_clear()
    # Explicit zero entries prevent sparse-weight interpolation from treating
    # missing influences as absent samples instead of zero.
    for v in donor.data.vertices:
        present={g.group for g in v.groups}
        for group in donor.vertex_groups:
            if group.index not in present:group.add([v.index],0.0,"REPLACE")
    ids=list(range(len(dst.data.vertices)))
    for group in dst.vertex_groups:group.remove(ids)
    select(dst)
    mod=dst.modifiers.new("Rest surface weight interpolation","DATA_TRANSFER")
    mod.object=donor
    mod.use_vert_data=True
    mod.data_types_verts={"VGROUP_WEIGHTS"}
    mod.vert_mapping="POLYINTERP_NEAREST"
    mod.layers_vgroup_select_src="ALL"
    mod.layers_vgroup_select_dst="NAME"
    mod.mix_mode="REPLACE"
    assert bpy.ops.object.modifier_apply(modifier=mod.name)=={"FINISHED"}
    names={b.name for b in rig.data.bones if b.use_deform}
    totals=[]
    for v in dst.data.vertices:
        active=[(g.group,g.weight) for g in v.groups if dst.vertex_groups[g.group].name in names and g.weight>0]
        total=sum(w for _,w in active)
        assert total>1e-6,(dst.name,v.index)
        totals.append(total)
        for idx,w in active:dst.vertex_groups[idx].add([v.index],w/total,"REPLACE")
    bpy.data.objects.remove(donor,do_unlink=True)
    return {"before_normalization_min":min(totals),"before_normalization_max":max(totals)}
def key_values(o):
    return list(o.data.shape_keys.key_blocks)[1:] if o.data.shape_keys else []
def zero_keys():
    for o in sources+refined:
        for key in key_values(o):key.value=0
def evaluated(o):
    ev=o.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh=ev.to_mesh()
    try:
        v=coords(mesh.vertices).astype(np.float64)
        m=np.asarray(ev.matrix_world,dtype=np.float64)
        return v@m[:3,:3].T+m[:3,3],topology(mesh)
    finally:ev.to_mesh_clear()

sig={o.name:source_signature(o) for o in sources}
refined=[]
pairs=[]
rows=[]
for src in sources:
    assert all(m.type=="ARMATURE" for m in src.modifiers),src.name
    assert len(src.modifiers)<=1
    source_keys=src.data.shape_keys
    if source_keys:
        assert source_keys.use_relative
        keys=list(source_keys.key_blocks)
        assert all(k.relative_key==keys[0] for k in keys[1:]),"Only basis-relative shape keys"
        rest=coords(keys[0].data)
    else:
        keys=[];rest=coords(src.data.vertices)
    base=bake_shape(src,rest,src.name+"_refined")
    faces=topology(base.data)
    assert len(base.data.vertices)>len(src.data.vertices)
    assert len(base.data.uv_layers)==len(src.data.uv_layers)
    assert [m.name for m in base.data.materials]==[m.name for m in src.data.materials]
    assert [g.name for g in base.vertex_groups]==[g.name for g in src.vertex_groups]
    transfer=transfer_weights(src,base) if src.modifiers else None
    w=weights(base) if src.modifiers else None
    shape_rows=[]
    if keys:
        basis=base.shape_key_add(name=keys[0].name,from_mix=False)
        for key in keys[1:]:
            tmp=bake_shape(src,coords(key.data),"Temporary subdivided shape")
            assert topology(tmp.data)==faces
            pos=coords(tmp.data.vertices)
            target=base.shape_key_add(name=key.name,from_mix=False)
            target.data.foreach_set("co",pos.ravel())
            target.slider_min=key.slider_min
            target.slider_max=key.slider_max
            target.interpolation=key.interpolation
            target.value=0
            delta=np.linalg.norm(pos-coords(basis.data),axis=1)
            shape_rows.append({"name":key.name,"max_delta":float(delta.max()),"moving_vertices":int(np.count_nonzero(delta>1e-7))})
            bpy.data.objects.remove(tmp,do_unlink=True)
        assert [k.name for k in base.data.shape_keys.key_blocks]==[k.name for k in keys]
    if src.modifiers:
        old=src.modifiers[0]
        arm=base.modifiers.new(old.name,"ARMATURE")
        arm.object=old.object
        arm.use_vertex_groups=old.use_vertex_groups
        arm.use_bone_envelopes=old.use_bone_envelopes
        arm.use_deform_preserve_volume=old.use_deform_preserve_volume
    assert base.parent==src.parent and base.parent_type==src.parent_type and base.parent_bone==src.parent_bone
    # For comparison only, append identical Simple subdivision AFTER the
    # original source's armature. The refined object skins the finer mesh.
    test=add_sub(src)
    pairs.append((src,base,test))
    refined.append(base)
    rows.append({"source":src.name,"refined":base.name,"source_vertices":len(src.data.vertices),
                 "refined_vertices":len(base.data.vertices),"source_faces":len(src.data.polygons),
                 "refined_faces":len(faces),"weight_sums":w,"weight_transfer":transfer,"shape_keys":shape_rows,
                 "uv_layers":len(base.data.uv_layers)})
assert any(s["moving_vertices"]>0 for row in rows for s in row["shape_keys"])
# Compare actual source animation states. The reference is the posed source
# evaluated with Simple subdivision after deformation; new vertices on an
# articulated edge may differ because skinning and interpolation do not commute.
ad=rig.animation_data
assert ad and ad.nla_tracks
tracks=list(ad.nla_tracks)
saved=[(t.mute,t.is_solo) for t in tracks]
frame=scene.frame_current
original_pose_position=rig.data.pose_position
original_key_values=[(k,k.value) for o in sources for k in key_values(o)]
clip_tracks=[t for t in tracks if t.strips and any(s.action for s in t.strips)]
assert clip_tracks
reference_world={}
def compare(label):
    bpy.context.view_layer.update()
    errors=[]
    world=[]
    motion=[]
    shape_motion=[]
    for src,dst,_ in pairs:
        v,f=evaluated(src);w,g=evaluated(dst)
        assert f==g,(src.name,len(f),len(g))
        d=np.linalg.norm(v-w,axis=1)
        assert np.isfinite(d).all()
        errors.extend(d.tolist())
        world.append(v)
        if label=="rest":reference_world[src.name]=v.copy()
        else:
            motion.extend(np.linalg.norm(v-reference_world[src.name],axis=1).tolist())
            if key_values(src):shape_motion.extend(np.linalg.norm(v-reference_world[src.name],axis=1).tolist())
    d=np.asarray(errors)
    extent=float(np.ptp(np.concatenate(list(reference_world.values())),axis=0).max())
    return {"label":label,"samples":len(d),"world_span":extent,"rms":float(np.sqrt(np.mean(d*d))),"p95":float(np.quantile(d,.95)),"max":float(d.max()),"relative_rms":float(np.sqrt(np.mean(d*d))/extent),"relative_max":float(d.max()/extent),"source_motion_max":max(motion,default=0.0),"source_morph_mesh_motion_max":max(shape_motion,default=0.0)}
checks=[]
zero_keys()
for t in tracks:t.is_solo=False;t.mute=True
rig.data.pose_position="REST"
checks.append(compare("rest"))
assert checks[-1]["relative_max"]<1e-5,checks[-1]
# Test each actual expression and a mixture, independent of skeleton motion.
morph_names=sorted({k.name for o in sources for k in key_values(o)})
for name in morph_names:
    for o in sources+refined:
        for key in key_values(o):key.value=float(key.name==name)
    checks.append(compare("expression "+name))
    assert checks[-1]["max"]<1e-5,checks[-1]
for o in sources+refined:
    for key in key_values(o):key.value=.35
checks.append(compare("mixed expressions"))
assert checks[-1]["max"]<1e-5,checks[-1]
zero_keys()
rig.data.pose_position="POSE"
# Test authored motion from three distinct clips at two frames each.
selected=sorted(clip_tracks,key=lambda t:(not any(s in t.name.lower() for s in ("walk","wave","dance")),t.name))[:3]
for t in selected:
    for x in tracks:x.mute=x!=t
    strip=t.strips[0]
    sampled_bones=[]
    for fraction in (.25,.7):
        scene.frame_set(round(strip.frame_start+(strip.frame_end-strip.frame_start)*fraction))
        zero_keys()
        checks.append(compare(t.name+" @ "+str(scene.frame_current)))
        sampled_bones.append(np.asarray([np.asarray(b.matrix) for b in rig.evaluated_get(bpy.context.evaluated_depsgraph_get()).pose.bones]))
    assert np.max(np.abs(sampled_bones[0]-sampled_bones[1]))>1e-5,"Inactive or stationary animation: "+t.name
    for o in sources+refined:
        for key in key_values(o):key.value=.35
    checks.append(compare(t.name+" with expressions"))
    zero_keys()
assert max(c["relative_max"] for c in checks)<.025 and max(c["relative_rms"] for c in checks)<.005,checks
# Restore original source rig and remove temporary comparison modifiers.
for t,(mute,solo) in zip(tracks,saved):t.mute=mute;t.is_solo=solo
rig.data.pose_position=original_pose_position
scene.frame_set(frame)
zero_keys()
for key,value in original_key_values:key.value=value
for src,dst,test in pairs:
    src.modifiers.remove(test)
    assert source_signature(src)==sig[src.name]
    src.hide_render=True;src.hide_set(True)
    dst.hide_render=False;dst.hide_set(False)
for o in bpy.context.view_layer.objects:o.select_set(False)
for o in refined+[rig]:o.select_set(True)
bpy.context.view_layer.objects.active=rig
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(out/"refined.blend"))
# Armature must remain live; applying all modifiers would destroy morph data.
props=bpy.ops.export_scene.gltf.get_rna_type().properties
kw={"filepath":str(out/"refined.glb"),"export_format":"GLB","use_selection":True,
    "export_apply":False,"export_skins":True,"export_morph":True,"export_animations":True}
if "export_all_influences" in props:kw["export_all_influences"]=True
elif "export_influence_nb" in props:kw["export_influence_nb"]=8
assert bpy.ops.export_scene.gltf(**kw)=={"FINISHED"}
# Verify actual glTF contains skin/weight, morph and animation data.
import struct
b=(out/"refined.glb").read_bytes()
n,kind=struct.unpack_from("<I4s",b,12)
assert kind==b"JSON"
d=json.loads(b[20:20+n])
assert d.get("skins") and d.get("animations")
primitives=[p for m in d["meshes"] for p in m["primitives"]]
skin_primitives=[p for p in primitives if {"JOINTS_0","WEIGHTS_0"}<=set(p["attributes"])]
assert skin_primitives
bl,kind=struct.unpack_from("<I4s",b,20+n)
assert kind == bytes((66, 73, 78, 0))
buf=b[28+n:28+n+bl]
def accessor(i):
    ac=d["accessors"][i];view=d["bufferViews"][ac["bufferView"]]
    dtype=np.dtype({5121:"u1",5123:"<u2",5125:"<u4",5126:"<f4"}[ac["componentType"]])
    count={"SCALAR":1,"VEC2":2,"VEC3":3,"VEC4":4}[ac["type"]]
    v=np.ndarray((ac["count"],count),dtype,buffer=buf,offset=view.get("byteOffset",0)+ac.get("byteOffset",0),
                 strides=(view.get("byteStride",dtype.itemsize*count),dtype.itemsize))
    return v.astype(np.float64)/np.iinfo(dtype).max if ac.get("normalized",False) else v
export_weights=[]
for prim in skin_primitives:
    attrs=prim["attributes"]
    sets=sorted(k for k in attrs if k.startswith("WEIGHTS_"))
    assert all(k.replace("WEIGHTS_","JOINTS_") in attrs for k in sets)
    w=np.concatenate([accessor(attrs[k]) for k in sets],axis=1)
    assert np.isfinite(w).all() and np.min(w)>=0 and np.max(np.abs(w.sum(axis=1)-1))<1e-5
    export_weights.append({"vertices":len(w),"sets":len(sets),"min_sum":float(w.sum(axis=1).min()),"max_sum":float(w.sum(axis=1).max()),"max_influences":int(np.count_nonzero(w>1e-7,axis=1).max())})
assert max(r["max_influences"] for r in export_weights)==max(r["weight_sums"]["max_influences"] for r in rows if r["weight_sums"])
targets=[p for p in primitives if p.get("targets")]
assert targets and all("POSITION" in target for p in targets for target in p["targets"])
assert set(morph_names)<=set(n for m in d["meshes"] for n in m.get("extras",{}).get("targetNames",[]))
animation_names=[x.get("name","") for x in d["animations"]]
bpy.ops.wm.read_factory_settings(use_empty=True)
assert bpy.ops.import_scene.gltf(filepath=str(out/"refined.glb"))=={"FINISHED"}
imported=[o for o in bpy.context.scene.objects if o.type=="MESH"]
assert imported and any(any(m.type=="ARMATURE" for m in o.modifiers) for o in imported)
assert set(morph_names)<=set(k.name for o in imported for k in key_values(o))
report={"source_sha256":hashlib.sha256(a.asset.read_bytes()).hexdigest(),"blender":bpy.app.version_string,
        "levels":a.levels,"meshes":rows,"checks":checks,"source_meshes_preserved":True,
        "animation_names":animation_names,"glb_skins":len(d["skins"]),"glb_primitives":len(primitives),"glb_skin_primitives":len(skin_primitives),
        "glb_morph_primitives":len(targets),"exported_weights":export_weights,"morph_names":morph_names,"glb_reimported":True}
(out/"report.json").write_text(json.dumps(report,indent=2)+"\n")
print(json.dumps(report,indent=2),flush=True)

"""Explicit opt-in preview attachment for replay-certified atlas candidates.

Operates on a copied mesh and commits only after UV/tangent validation.
The host certificate is a trusted local replay record, not a signature or
authorization to replace a production asset.
"""
import json
from pathlib import Path
import bpy
import numpy as np
from .atlas_pipeline import sha,atlas_material,attachment_digest
from .chartmesh import mesh_charts,mesh_digest,raster_charts

def _uv(me,layer):
    a=np.empty(len(me.loops)*2,np.float32);layer.data.foreach_get("uv",a);return a.reshape(-1,2)

def _tangent(me,name):
    me.calc_tangents(uvmap=name)
    tangent=np.empty(len(me.loops)*3,np.float32)
    sign=np.empty(len(me.loops),np.float32)
    me.loops.foreach_get("tangent",tangent);me.loops.foreach_get("bitangent_sign",sign)
    me.free_tangents()
    return tangent.reshape(-1,3),sign

def attach_candidate(low,stage_folder,candidate_folder,*,preview=False,lightmap_uv="UV1",tangent_tolerance=1e-4):
    if preview is not True:raise ValueError("Explicit preview=True is required")
    if not 0<=tangent_tolerance<=1e-4:raise ValueError("Invalid tangent tolerance")
    source,dest=Path(stage_folder),Path(candidate_folder)
    meta=json.loads((source/"stage.json").read_text())
    manifest=json.loads((dest/"candidate.json").read_text())
    cert=json.loads((dest/"certificate.json").read_text())
    names={"candidate_uv0.npz","albedo.png","normal.png","roughness.png","metallic.png","metallic_roughness.png"}
    source_names={"geometry.npz","hits.npy","coverage.json","albedo.png","normal.png","roughness.png","metallic.png"}
    if (meta["schema"]!=1 or manifest["schema"]!=2 or cert["schema"]!=1
        or manifest["status"]!="candidate_only" or cert["status"]!="replayed_candidate_only"
        or cert["renderer_approval"] is not False or cert["candidate_sha256"]!=sha(dest/"candidate.json")
        or manifest["stage_sha256"]!=sha(source/"stage.json") or cert["stage_sha256"]!=manifest["stage_sha256"]
        or cert["files"]!=manifest["files"] or set(cert["files"])!=names or set(meta["files"])!=source_names):
        raise ValueError("Candidate or source certificate mismatch")
    for directory,files in ((source,meta["files"]),(dest,cert["files"])):
        for n,d in files.items():
            if sha(directory/n)!=d:raise ValueError("Digest mismatch: "+n)
    uv_name=meta["uv_name"];old=low.data
    if low.type!="MESH" or low.modifiers or old.shape_keys or len(old.materials)!=1 or [u.name for u in old.uv_layers]!=[uv_name,lightmap_uv]:
        raise ValueError("Expected explicit single-material mesh with UV0 and UV1")
    arrays=mesh_charts(low,uv_name)
    if mesh_digest(arrays)!=meta["mesh_sha256"]:raise ValueError("Source mesh changed after bake")
    if meta.get("attachment_sha256")!=attachment_digest(low):raise ValueError("Source normals, transform or UV layers changed; restage")
    with np.load(dest/"candidate_uv0.npz",allow_pickle=False) as g:
        if set(g.files)!={"uv","chart","vertices","positions"}:raise ValueError("Unexpected candidate arrays")
        for n,a in zip(("chart","vertices","positions"),arrays[1:]):
            if not np.array_equal(g[n],a):raise ValueError("Physical chart or mesh mismatch")
        uv=g["uv"]
    if uv.shape!=arrays[0].shape or not np.isfinite(uv).all():raise ValueError("Invalid candidate UVs")
    if not np.array_equal(uv,uv.astype(np.float32).astype(np.float64)):raise ValueError("UVs not certified at float32 precision")
    aliases={int(k):int(v) for k,v in cert["aliases"].items()}
    if set(aliases)!=set(map(int,arrays[1])) or any(aliases.get(v)!=v for v in aliases.values()):
        raise ValueError("Invalid canonical mapping")
    storage=np.array([aliases[int(k)] for k in arrays[1]],dtype=np.int32)
    size=meta["size"]
    raster_charts(uv,storage,size,size)
    old.calc_loop_triangles();loop_uv=np.full((len(old.loops),2),np.nan,np.float32)
    for tri,coords in zip(old.loop_triangles,uv):
        for idx,value in zip(tri.loops,coords):
            if np.isfinite(loop_uv[idx]).all() and not np.array_equal(loop_uv[idx],value):
                raise ValueError("Conflicting triangle-loop UV assignment")
            loop_uv[idx]=value
    if not np.isfinite(loop_uv).all():raise ValueError("Unassigned loops")
    lightmap=_uv(old,old.uv_layers[lightmap_uv])
    tangent,sign=_tangent(old,uv_name)
    if not np.isfinite(tangent).all() or np.any(np.linalg.norm(tangent,axis=1)<.99):raise ValueError("Invalid source tangents")
    copy=old.copy()
    prior_materials=set(bpy.data.materials);prior_images=set(bpy.data.images)
    try:
        copy.uv_layers[uv_name].data.foreach_set("uv",loop_uv.ravel())
        copy.update();copy.calc_loop_triangles()
        stored=np.array([[tuple(copy.uv_layers[uv_name].data[i].uv) for i in t.loops] for t in copy.loop_triangles])
        if not np.array_equal(stored,uv) or not np.array_equal(_uv(copy,copy.uv_layers[lightmap_uv]),lightmap):
            raise ValueError("UV readback mismatch")
        if not np.array_equal(np.array([tuple(t.vertices) for t in copy.loop_triangles]),arrays[2]):
            raise ValueError("Triangle ordering changed")
        new_tangent,new_sign=_tangent(copy,uv_name)
        delta=float(np.max(np.linalg.norm(new_tangent-tangent,axis=1)))
        if not np.isfinite(delta) or delta>tangent_tolerance or not np.array_equal(sign,new_sign):
            raise ValueError("Tangent frame changed")
        material=atlas_material(dest,uv_name);copy.materials[0]=material
        copy.uv_layers.active=copy.uv_layers[uv_name];copy.uv_layers[uv_name].active_render=True
        low.data=copy
    except Exception:
        bpy.data.meshes.remove(copy)
        for m in set(bpy.data.materials)-prior_materials:
            if not m.users:bpy.data.materials.remove(m)
        for im in set(bpy.data.images)-prior_images:
            if not im.users:bpy.data.images.remove(im)
        raise
    return dict(preview=True,physical_charts=len(aliases),storage_charts=len(set(aliases.values())),
                max_tangent_delta=delta,uv1_preserved=True,source_mesh_preserved=old!=copy)

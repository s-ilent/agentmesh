"""Retopologize and bake an organic asset using CurioMesh's actual agent commands."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import time

import bpy
import bmesh
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

p=argparse.ArgumentParser(description=__doc__)
p.add_argument("asset",type=Path)
p.add_argument("out",type=Path)
p.add_argument("--detail",type=int,default=6)
p.add_argument("--resolution",choices=["512","1024"],default="512")
a=p.parse_args(sys.argv[sys.argv.index("--")+1:])
a.out=a.out.resolve()
a.out.mkdir(parents=True,exist_ok=False)
sys.path.insert(0,os.environ["AGENTMESH_SRC"])
from agentmesh.toolkits import enable
enable("CurioMesh")
from CurioMesh import agentcmd
replies=[]
def call(name,args=None):
    reply=agentcmd.run(name,args)
    replies.append({"command":name,"reply":reply})
    (a.out/"commands.json").write_text(json.dumps(replies,indent=2,default=str))
    if not reply["ok"]:
        raise RuntimeError(f"{name}: {reply}")
    return reply["result"]
def wait():
    for _ in range(12):
        state=call("job.wait",{"seconds":15})
        if not state["running"]:
            return state
    raise RuntimeError("CurioMesh job exceeded 180s")
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)
if a.asset.suffix.lower()==".obj":
    bpy.ops.wm.obj_import(filepath=str(a.asset.resolve()))
else:
    bpy.ops.import_scene.gltf(filepath=str(a.asset.resolve()))
meshes=[o for o in bpy.context.scene.objects if o.type=="MESH"]
assert len(meshes)==1,"Supply a single static organic mesh"
src=meshes[0]
src.name="Organic donor"
bpy.context.view_layer.objects.active=src
src.select_set(True)
bpy.ops.object.transform_apply(location=True,rotation=True,scale=True)
# Use physical units for the bake. Normalize only the imported working copy
# to a 0.4m maximum dimension; keep the source file untouched.
scale=.4/max(src.dimensions)
src.scale=(scale,)*3
bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
def geom(o):
    m=o.data
    v=np.array([tuple(v.co) for v in m.vertices],np.float32)
    faces=[tuple(p.vertices) for p in m.polygons]
    return v,faces
def digest(o):
    v,f=geom(o)
    return hashlib.sha256(v.tobytes()+repr(f).encode()).hexdigest()
def topology(o):
    bm=bmesh.new()
    try:
        bm.from_mesh(o.data)
        return {"verts":len(bm.verts),"faces":len(bm.faces),"quads":sum(len(f.verts)==4 for f in bm.faces),
                "nonmanifold_edges":sum(not e.is_manifold for e in bm.edges),
                "zero_area_faces":sum(f.calc_area()<=1e-14 for f in bm.faces)}
    finally:bm.free()
def sampled_error(a,b):
    v,f=geom(a);w,g=geom(b)
    tree=BVHTree.FromPolygons(w.tolist(),g,all_triangles=False)
    # Vertices and face centers in both directions; not exact Hausdorff distance.
    pts=list(v)+[v[list(face)].mean(axis=0) for face in f]
    dist=np.array([tree.find_nearest(Vector(p))[3] for p in pts])
    return {"samples":len(pts),"rms_m":float(np.sqrt(np.mean(dist**2))),
            "p95_m":float(np.quantile(dist,.95)),"max_m":float(dist.max())}
source_hash=digest(src)
source_stats=topology(src)
source_file_hash=hashlib.sha256(a.asset.read_bytes()).hexdigest()
started=time.perf_counter()
call("auto.start",{"use":"GAME","detail":a.detail})
assert wait()["has_result"]
numbers=call("result.numbers")
print("AUTO_RESULT",json.dumps(numbers),flush=True)
assert numbers["faces"]<source_stats["faces"] and numbers["view_change_pct"]<12,numbers
# Use original bake command, not an independently implemented transfer.
bpy.context.scene.render.engine="CYCLES"
bpy.context.scene.cycles.device="CPU"
bpy.context.scene.render.threads_mode="FIXED"
bpy.context.scene.render.threads=4
call("bake.set",{"detail":"NORMAL","size":a.resolution,"sets":1})
reply=call("apply",{"mode":"NEW","bake":"NORMAL","bake_size":a.resolution,"uvs":False})
wait()
receiver=bpy.data.objects.get(reply.get("object",""))
if receiver is None or receiver==src:
    receiver=bpy.context.view_layer.objects.active
assert receiver and receiver!=src and receiver.type=="MESH",reply
assert digest(src)==source_hash
stats=topology(receiver)
assert stats["zero_area_faces"]==0 and stats["faces"]<source_stats["faces"],stats
assert stats["nonmanifold_edges"]<=source_stats["nonmanifold_edges"],stats
assert receiver.data.uv_layers.active
normal_images={}
for mat in receiver.data.materials:
    if not mat or not mat.use_nodes:continue
    for node in mat.node_tree.nodes:
        if node.type!="NORMAL_MAP":continue
        for link in node.inputs["Color"].links:
            image=getattr(link.from_node,"image",None)
            if image:
                normal_images[image.name]=image
assert normal_images,"No normal map connected to receiver"
image_rows=[]
for i,im in enumerate(normal_images.values()):
    assert tuple(im.size)==(int(a.resolution),)*2
    data=np.empty(len(im.pixels),np.float32)
    im.pixels.foreach_get(data)
    rgb=data.reshape(-1,4)[:,:3]
    assert np.isfinite(rgb).all() and np.ptp(rgb[:,0])>.05
    im.filepath_raw=str(a.out/f"normal-{i}.png")
    im.file_format="PNG"
    im.save()
    im.pack()
    image_rows.append({"name":im.name,"size":list(im.size),"rgb_std":rgb.std(axis=0).tolist(),
                       "file":f"normal-{i}.png"})
assert hashlib.sha256(a.asset.read_bytes()).hexdigest()==source_file_hash
errors={"source_to_receiver":sampled_error(src,receiver),"receiver_to_source":sampled_error(receiver,src)}
assert max(x["p95_m"] for x in errors.values())<.02,errors
# Save the editable quad receiver and original donor; export the baked receiver only.
src.hide_render=True
src.hide_set(True)
for o in bpy.context.selected_objects:o.select_set(False)
receiver.hide_set(False)
receiver.select_set(True)
bpy.context.view_layer.objects.active=receiver
bpy.ops.wm.save_as_mainfile(filepath=str(a.out/"organic.blend"))
assert bpy.ops.export_scene.gltf(filepath=str(a.out/"organic.glb"),export_format="GLB",use_selection=True,
    export_apply=True,export_texcoords=True,export_normals=True,export_tangents=True)=={"FINISHED"}
report={"blender":bpy.app.version_string,"source_sha256":source_file_hash,
        "source":source_stats,"receiver":stats,"upstream_result":numbers,"normal_maps":image_rows,
        "sampled_surface_error":errors,"source_preserved":True,"working_scale":scale,
        "seconds":time.perf_counter()-started}
(a.out/"report.json").write_text(json.dumps(report,indent=2)+"\n")
print(json.dumps(report,indent=2),flush=True)

"""Use the original CurioMesh native CPU path and guarded topology tools."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import time
from collections import Counter
import bpy
import bmesh
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

p=argparse.ArgumentParser(description=__doc__)
p.add_argument("asset",type=Path)
p.add_argument("out",type=Path)
p.add_argument("--native",action="store_true")
a=p.parse_args(sys.argv[sys.argv.index("--")+1:])
a.out=a.out.resolve()
a.out.mkdir(parents=True,exist_ok=False)
os.environ["CURIOMESH_TURBO"]="1" if a.native else "0"
os.environ["CURIOMESH_GPU"]="0"
os.environ["RAYON_NUM_THREADS"]="4"
sys.path.insert(0,os.environ["AGENTMESH_SRC"])
from agentmesh.toolkits import enable
enable("CurioMesh")
from CurioMesh import turbo, agentcmd, guided
assert turbo.available()==a.native,turbo.status()
calls=Counter()
# Record successful use of original native wrappers, not just import success.
for name in ("reducer","quad_reducer","topology_summary","topology_counts","pictures","pair_seeds","face_tree","point_tree"):
    fn=getattr(turbo,name)
    def counted(*args,_fn=fn,_name=name,**kwargs):
        r=_fn(*args,**kwargs)
        if r is not None:calls[_name]+=1
        return r
    setattr(turbo,name,counted)
replies=[]
def call(name,args=None):
    reply=agentcmd.run(name,args)
    replies.append({"name":name,"reply":reply})
    (a.out/"commands.json").write_text(json.dumps(replies,indent=2,default=str))
    if not reply["ok"]:raise RuntimeError(f"{name}: {reply}")
    return reply["result"]
def signature():
    res=guided.state["res"]
    points=np.asarray(res["co"],np.float64)
    faces=[tuple(f) for f in res["faces"]]
    return hashlib.sha256(points.tobytes()+repr(faces).encode()).hexdigest()
def geom(o):
    return np.array([tuple(v.co) for v in o.data.vertices],np.float64),[tuple(f.vertices) for f in o.data.polygons]
def error(a,b):
    v,f=geom(a);w,g=geom(b)
    tree=BVHTree.FromPolygons(w.tolist(),g)
    pts=list(v)+[v[list(face)].mean(axis=0) for face in f]
    d=np.array([tree.find_nearest(Vector(p))[3] for p in pts])
    return {"p95_m":float(np.quantile(d,.95)),"max_m":float(d.max())}
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)
bpy.ops.wm.obj_import(filepath=str(a.asset.resolve()))
src=bpy.context.object
assert src and src.type=="MESH"
src.name="Organic donor"
bpy.ops.object.transform_apply(location=True,rotation=True,scale=True)
src.scale=(.4/max(src.dimensions),)*3
bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
v,f=geom(src)
source_hash=hashlib.sha256(v.tobytes()+repr(f).encode()).hexdigest()
start=time.perf_counter()
call("auto.start",{"use":"GAME","detail":6})
for _ in range(12):
    state=call("job.wait",{"seconds":15})
    if not state["running"]:break
assert not state["running"] and state["has_result"],state
auto_time=time.perf_counter()-start
auto_calls=dict(calls)
if a.native:assert auto_calls.get("reducer",0)>0 or auto_calls.get("pair_seeds",0)>0,auto_calls
else:assert not auto_calls
before=call("result.numbers")
original=signature()
refined=before
chosen=None
if a.native:
    call("tools.scope",{"scope":"WHOLE"})
    listing=call("tools.list")["tools"]
    names={t["tool"] for t in listing}
    # Whole-surface relaxation can introduce bad faces around thin features.
    # Prefer smaller spatially coherent patches selected from the actual mesh.
    res=guided.state["res"]
    xyz=np.asarray(res["co"])
    centers=np.array([xyz[list(f)].mean(axis=0) for f in res["faces"]])
    mid=np.median(centers,axis=0)
    patches=[None]
    for axis in (0,1,2):
        for q in (.25,.5,.75):
            point=mid.copy()
            point[axis]=np.quantile(centers[:,axis],q)
            ids=np.argsort(np.linalg.norm(centers-point,axis=1))[:max(20,len(centers)//12)]
            patches.append([int(i) for i in ids])
    attempts=[(patch,tool,settings) for patch in patches for tool,settings in
              [("tool_source_relax",{"strength":.25}),("tool_square_up",{})]]
    for patch,tool,settings in attempts:
        if patch is not None:
            call("tools.scope",{"scope":"SELECTION","faces":patch})
        else:
            call("tools.scope",{"scope":"WHOLE"})
        if tool not in names:continue
        preview=call("tools.preview",{"tool":tool,"settings":settings})
        assert signature()==original,"Preview changed the live result"
        if preview["would_keep"] and preview.get("gain"):
            result=call("tools.run",{"tool":tool,"settings":settings})
            assert result["kept"]==1
            after=signature()
            assert after!=original
            call("history.undo")
            assert signature()==original
            call("history.redo")
            assert signature()==after
            refined=call("result.numbers")
            chosen={"tool":tool,"settings":settings,"scope_face_ids":patch,"preview":preview,"result":result,"undo_redo_exact":True}
            break
    assert chosen is not None,"No guarded refinement candidate improved the result"
assert refined["view_change_pct"]<12 and refined["faces"]<len(f)
reply=call("apply",{"mode":"NEW","bake":"OFF","uvs":False})
receiver=bpy.data.objects[reply["object"]]
assert receiver!=src
v,f=geom(src)
assert hashlib.sha256(v.tobytes()+repr(f).encode()).hexdigest()==source_hash
bm=bmesh.new()
try:
    bm.from_mesh(receiver.data)
    assert all(e.is_manifold for e in bm.edges)
    assert all(len(f.verts)==4 and f.calc_area()>1e-14 for f in bm.faces)
    topology={"vertices":len(bm.verts),"quads":len(bm.faces),"nonmanifold_edges":0}
finally:bm.free()
errors={"source_to_receiver":error(src,receiver),"receiver_to_source":error(receiver,src)}
assert max(x["p95_m"] for x in errors.values())<.008,errors
src.hide_render=True
src.hide_set(True)
bpy.ops.wm.save_as_mainfile(filepath=str(a.out/"retopology.blend"))
report={"native":a.native,"turbo":turbo.status(),"native_calls_auto":auto_calls,"native_calls_total":dict(calls),
        "auto_wall_seconds":auto_time,"auto":before,"refined":refined,"operation":chosen,
        "topology":topology,"sampled_surface_error":errors,"source_preserved":True,
        "source_file_sha256":hashlib.sha256(a.asset.read_bytes()).hexdigest()}
(a.out/"report.json").write_text(json.dumps(report,indent=2,default=str)+"\n")
print(json.dumps(report,indent=2,default=str),flush=True)

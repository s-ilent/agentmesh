"""Apply detail split to a fresh staged fixture and bake original high donor."""

# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import sys,json,hashlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bpy,numpy as np
from agentmesh.chartmesh import mesh_charts,mesh_digest
from agentmesh.atlas_pipeline import stage
from agentmesh.core import diagnostics
from agentmesh.assembly import part_offsets
out=Path(sys.argv[sys.argv.index("--")+1])
low=bpy.data.objects["LP"];high=bpy.data.objects["HP"];old=low.data
receipt=json.loads((out/"split.json").read_text())
for name in ("source","split"):
    assert hashlib.sha256((out/(name+".npz")).read_bytes()).hexdigest()==receipt[name+"_npz_sha256"]
with np.load(out/"source.npz",allow_pickle=False) as g:src={k:g[k] for k in g.files}
with np.load(out/"split.npz",allow_pickle=False) as g:dst={k:g[k] for k in g.files}
a=mesh_charts(low,"UV0");assert np.array_equal(a[0],src["uv"]) and np.array_equal(a[2],src["vertices"]) and np.array_equal(a[3],src["positions"])
assert len(old.materials)==1 and len(old.uv_layers)==2 and not old.shape_keys and not low.modifiers
old.calc_loop_triangles()
old_uv1=np.array([[tuple(old.uv_layers["UV1"].data[i].uv) for i in t.loops] for t in old.loop_triangles])
old_n=np.array([[tuple(old.corner_normals[i].vector) for i in t.loops] for t in old.loop_triangles])
assert np.array_equal(old_uv1,src["uv1"]) and np.array_equal(old_n,src["corner_normals"])
P,F=dst["positions"],dst["vertices"];parents=dst["parent"];B=dst["barycentric"]
assert np.max(abs(np.einsum("fij,fjk->fik",B,src["positions"][src["vertices"][parents]])-P[F]))<1e-9
assert np.array_equal(np.einsum("fij,fjk->fik",B,src["uv1"][parents]).astype(np.float32),dst["uv1"].astype(np.float32))
me=bpy.data.meshes.new("Detail-local receiver");me.from_pydata(P.tolist(),[],F.tolist());me.update()
me.materials.append(old.materials[0])
for face,sm in zip(me.polygons,dst["smooth"]):face.use_smooth=bool(sm)
for key,name in (("uv","UV0"),("uv1","UV1")):
    layer=me.uv_layers.new(name=name)
    for poly,coords in zip(me.polygons,dst[key]):
        for li,co in zip(poly.loop_indices,coords):layer.data[li].uv=co
# Corner normals are copied/interpolated on original planar faces. Preserve
# source smoothing flags and reject excessive normal change after mesh creation.
me.normals_split_custom_set(dst["corner_normals"].reshape(-1,3).tolist())
me.uv_layers.active=me.uv_layers["UV0"];me.uv_layers["UV0"].active_render=True
me.update()
actual=np.array([tuple(n.vector) for n in me.corner_normals]).reshape(-1,3,3)
delta=float(np.max(np.linalg.norm(actual-dst["corner_normals"],axis=2)))
if delta>1e-3:raise ValueError("Corner normal change "+str(delta))
# Build a new object without changing original mesh; recreate explicit part groups.
new=bpy.data.objects.new("LP_detail",me);bpy.context.scene.collection.objects.link(new)
new.matrix_world=low.matrix_world
for j in range(7):
    group=new.vertex_groups.new(name=f"PART_{j}")
    ids=np.flatnonzero(np.all(dst["assembly_offsets"]==[-j*.35,0,0],axis=1))
    group.add(ids.tolist(),1.,"REPLACE")
low.name="LP_original";low.hide_set(True);low.hide_render=True
new.name="LP";a2=mesh_charts(new,"UV0")
assert np.array_equal(a2[0],dst["uv"]) and np.array_equal(a2[2],F) and np.array_equal(a2[3],P.astype(np.float32).astype(float))
uv1=np.array([[tuple(me.uv_layers["UV1"].data[i].uv) for i in t.loops] for t in me.loop_triangles])
assert np.array_equal(uv1,dst["uv1"])
diag=diagnostics(new)
assert diag["nonmanifold_edges"]==0 and diag["degenerate_faces"]==0
stage(new,high,out/"raw",size=512,assembly_offsets=dst["assembly_offsets"])
(out/"apply-report.json").write_text(json.dumps(dict(max_corner_normal_delta=delta,uv1_readback_exact=True,source_mesh_retained=True,low=diag),indent=2))
bpy.ops.wm.save_as_mainfile(filepath=str(out/"stage.blend"))

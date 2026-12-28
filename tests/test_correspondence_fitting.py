
# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bpy,numpy as np
from agentmesh.correspondence import automatic_transfer,infer_charts,transfer_uv_auto
from agentmesh.feature_guard import sharp_segments,compare
from agentmesh.fitting import fit_surface,skin_weights,fit_object,transfer_groups
from agentmesh import primitives,mesh_edit
from agentmesh.mesh_inspect import evaluated
bpy.ops.wm.read_factory_settings(use_empty=True)
# Two coplanar UV charts share a geometric seam at x=0.
p=np.array([[-1,0,0],[0,0,0],[1,0,0],[-1,1,0],[0,1,0],[1,1,0]],float)*.1
f=np.array([[0,1,4],[0,4,3],[1,2,5],[1,5,4]])
c=np.array([1,1,2,2]);uv=p[f][:,:,:2].copy()
uv[2:]+=2
# Four child triangles per source triangle, preserving common vertices.
v=p.tolist();lookup={tuple(x):i for i,x in enumerate(v)}
tf=[]
for t in p[f]:
    a,b,d=t
    tris=[[a,(a+b)/2,(a+d)/2],[(a+b)/2,b,(b+d)/2],[(a+d)/2,(b+d)/2,d],[(a+b)/2,(b+d)/2,(a+d)/2]]
    for tri in tris:
        ids=[]
        for x in tri:
            key=tuple(x)
            if key not in lookup:lookup[key]=len(v);v.append(x.tolist())
            ids.append(lookup[key])
        tf.append(ids)
tp=np.asarray(v);tf=np.asarray(tf)
result,tc,report=automatic_transfer(p,f,c,uv,tp,tf,max_distance_m=.002,ambiguity_m=.00001)
assert np.array_equal(tc,np.repeat(c,4))
expected=tp[tf][:,:,:2].copy();expected[tc==2]+=2
assert np.max(abs(result-expected))<1e-6
negative=[]
def reject(name,fn):
    try:fn()
    except ValueError as e:negative.append({"test":name,"reason":str(e)})
    else:raise AssertionError(name)
reject("crossed seam",lambda:infer_charts(p,f,c,p,np.array([[0,2,5]]),max_distance_m=.2,ambiguity_m=.000001))
reject("coincident ambiguous surfaces",lambda:infer_charts(p,np.r_[f,f],np.r_[c,c+2],tp,tf,max_distance_m=.002))
# Explicit parts remove ambiguity of coincident shells.
labels,part_report=infer_charts(p,np.r_[f,f],np.r_[c,c+2],tp,tf,
 source_part=np.r_[np.zeros(4,int),np.ones(4,int)],target_part=np.ones(len(tf),int),max_distance_m=.002)
assert np.array_equal(labels,np.repeat(c+2,4))
# Feature gate accepts subdivided but geometrically identical sharp edges.
cube=primitives.box("cube",(.1,.1,.1));a,b=evaluated(cube)
seg=sharp_segments(a,b)
mid=seg.mean(1);split=np.concatenate([np.stack([seg[:,0],mid],axis=1),np.stack([mid,seg[:,1]],axis=1)])
feature=compare(seg,split,max_error_m=1e-7,spacing_m=.005)
assert len(seg)==12
reject("missing sharp feature",lambda:compare(seg,seg[1:],max_error_m=.002,spacing_m=.003))
reject("displaced feature",lambda:compare(seg,seg+[.01,0,0],max_error_m=.001,spacing_m=.003))
# Actual candidate integrated with feature guard. Sphere has no sharp
# features at this angle; native voxel candidate must pass same gate.
bpy.ops.mesh.primitive_uv_sphere_add(segments=24,ring_count=12,radius=.05)
sphere=bpy.context.object
for layer in list(sphere.data.uv_layers):sphere.data.uv_layers.remove(layer)
candidate,rr=mesh_edit.remesh(sphere,mode="voxel",voxel_m=.004,max_error_m=.005,feature_error_m=.001,feature_angle_deg=75.)
assert rr["feature_gate"]["passes"]
# Surface fitting on a planar receiver with small initially uneven clearance.
body=np.array([[-.2,-.2,0],[.2,-.2,0],[.2,.2,0],[-.2,.2,0]])
bf=np.array([[0,1,2],[0,2,3]])
garment=np.array([[-.05,-.05,.003],[.05,-.05,.007],[.05,.05,.008],[-.05,.05,.006]])
gf=bf.copy()
fit,fr=fit_surface(garment,gf,body,bf,clearance_m=.003,max_move_m=.01,max_strain=.05,pins=[0])
assert np.allclose(fit[:,2],.003,atol=1e-8)
assert np.array_equal(fit[0],garment[0])
reject("movement budget",lambda:fit_surface(garment,gf,body,bf,clearance_m=.003,max_move_m=.001))
reject("reversed garment",lambda:fit_surface(garment,gf[:,::-1],body,bf))
weights=np.array([[1,0,0],[0,1,0],[0,0,1],[1,0,0]],float)
w,wr=skin_weights(body,bf,weights,[[0,0,.003],[.1,-.05,.003]],max_distance_m=.01,max_influences=2)
assert np.allclose(w.sum(1),1) and np.count_nonzero(w,axis=1).max()<=2
assert np.allclose(w[0],[.5,0,.5],atol=1e-6)
reject("weight loss budget",lambda:skin_weights(body,bf,weights,[[.1,-.05,.003]],max_distance_m=.01,max_influences=1,max_discarded_weight=.01))
def object_mesh(name,v,f):
    me=bpy.data.meshes.new(name);me.from_pydata(v.tolist(),[],f.tolist());me.update()
    o=bpy.data.objects.new(name,me);bpy.context.collection.objects.link(o)
    return o
src=object_mesh("source charts",p,f);dst=object_mesh("target charts",tp,tf)
layer=src.data.uv_layers.new(name="UVMap")
for i,face in enumerate(src.data.polygons):
    for j,k in enumerate(face.loop_indices):layer.data[k].uv=tuple(uv[i,j])
bpy.context.view_layer.update()
layer,labels,obj_report=transfer_uv_auto(src,dst,max_distance_m=.002)
assert np.array_equal(labels,tc)
actual=np.array([[tuple(layer.data[k].uv) for k in face.loop_indices] for face in dst.data.polygons])
assert np.allclose(actual,expected,atol=1e-6,rtol=0)
reject("existing UV",lambda:transfer_uv_auto(src,dst,max_distance_m=.002))
bod=object_mesh("body",body,bf);gar=object_mesh("garment",garment,gf)
for i,k in enumerate(("A","B","C")):
    grp=bod.vertex_groups.new(name=k)
    for j in np.flatnonzero(weights[:,i]):grp.add([int(j)],float(weights[j,i]),"REPLACE")
bpy.context.view_layer.update()
fitted,fit_report=fit_object(gar,bod,clearance_m=.003,max_move_m=.01,max_strain=.05,pins=[0])
group_report=transfer_groups(bod,fitted,groups=["A","B","C"],max_distance_m=.01,max_influences=2)
assert len(gar.vertex_groups)==0 and len(fitted.vertex_groups)==3
assert np.allclose([sum(a.weight for a in v.groups) for v in fitted.data.vertices],1.,atol=1e-6)
print("RESULT",json.dumps({"automatic_chart":report["inference"],"max_uv_error":float(abs(result-expected).max()),
 "part_disambiguation":part_report,"feature_guard":feature,"native_candidate":rr,"fit":fr,"weights":wr,"object_uv_transfer":obj_report["inference"],"object_group_transfer":group_report,"negative_controls":negative}))

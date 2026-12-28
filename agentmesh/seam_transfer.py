"""Explicit chart/part constrained corner-attribute transfer in Blender.

Targets must supply a source chart label per triangle. Never infer a UV
chart across a seam. Interpolates corner attributes within that chart.
"""
import numpy as np
from mathutils import Vector
from .mesh_inspect import bvh

def transfer(p,f,source_chart,corner_values,target_p,target_f,target_chart,*,max_distance_m,normal_dot_min=.2):
    p,f,tp,tf=map(np.asarray,(p,f,target_p,target_f))
    c,tc=np.asarray(source_chart),np.asarray(target_chart)
    v=np.asarray(corner_values,float)
    for a,b in ((p,f),(tp,tf)):
        if a.ndim!=2 or a.shape[1]!=3 or not np.isfinite(a).all() or b.ndim!=2 or b.shape[1]!=3 or b.dtype.kind not in "iu" or not len(b) or np.any(b<0) or np.any(b>=len(a)):
            raise ValueError("Invalid triangle mesh")
    if c.shape!=(len(f),) or tc.shape!=(len(tf),) or v.ndim not in (2,3) or v.shape[:2]!=(len(f),3) or not np.isfinite(v).all() or not set(tc)<=set(c):
        raise ValueError("Invalid or missing chart labels/corner values")
    if not np.isfinite(max_distance_m+normal_dot_min) or max_distance_m<0 or not -1<=normal_dot_min<=1:raise ValueError("Invalid transfer limits")
    def normals(a,b):
        q=a[b];n=np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0]);l=np.linalg.norm(n,axis=1)
        if np.any(l<=1e-16):raise ValueError("Degenerate triangle")
        return n/l[:,None]
    sn,tn=normals(p,f),normals(tp,tf)
    trees={}
    for k in set(tc):
        ids=np.flatnonzero(c==k);trees[k]=(ids,bvh(p,f[ids]))
    result=np.empty((len(tf),3)+v.shape[2:]);parents=np.empty((len(tf),3),np.int32);weights=np.empty((len(tf),3,3));distances=np.empty((len(tf),3))
    for j,tri in enumerate(tf):
        ids,tree=trees[tc[j]]
        for i,x in enumerate(tp[tri]):
            loc,_,k,d=tree.find_nearest(Vector(x))
            if k is None or d>max_distance_m:raise ValueError("Target outside labelled source distance")
            k=int(ids[k])
            if sn[k]@tn[j]<normal_dot_min:raise ValueError("Source/target normals disagree")
            a,b,z=p[f[k]];w=np.linalg.lstsq(np.column_stack((b-a,z-a)),np.asarray(loc)-a,rcond=None)[0];w=np.r_[1-w.sum(),w]
            if w.min()<-1e-5 or w.max()>1+1e-5:raise ValueError("Invalid barycentric result")
            result[j,i]=w@v[k];parents[j,i]=k;weights[j,i]=w;distances[j,i]=d
    return result,dict(parent=parents,barycentric=weights,distance_m=distances,
        max_distance_m=float(distances.max()),chart_labels_preserved=True)

def audit_corner_continuity(f,chart,values,*,tol=1e-6):
    """At any vertex within a declared chart, corner values must agree.
    Different charts may intentionally disagree. Use for continuous UVs,
    not split normals or arbitrary discontinuous corner data."""
    f,c,v=np.asarray(f),np.asarray(chart),np.asarray(values)
    if f.shape!=v.shape[:2] or c.shape!=(len(f),) or not np.isfinite(v).all() or not np.isfinite(tol) or tol<0:raise ValueError("Invalid continuity input")
    seen={};err=0.
    for i,t in enumerate(f):
        for j,x in enumerate(t):
            key=(c[i],int(x));value=v[i,j]
            if key in seen:err=max(err,float(np.max(abs(value-seen[key]))))
            else:seen[key]=value
    if err>tol:raise ValueError("Within-chart corner discontinuity")
    return dict(max_corner_delta=err,chart_vertex_pairs=len(seen))

def transfer_uv(source,target,source_chart,target_chart,*,source_layer="UVMap",target_layer="TransferredUV",max_distance_m,normal_dot_min=.2,continuity_tol=1e-6):
    """Copy a declared UV chart map between explicit triangulated objects.
    Does not solve chart discovery or guarantee globally overlap-free UVs.
    Existing target UV layer is not overwritten.
    """
    def extract(o):
        if o.type!="MESH" or o.mode!="OBJECT" or o.modifiers or o.data.shape_keys or any(len(f.vertices)!=3 for f in o.data.polygons):
            raise ValueError("Expected explicit static triangulated mesh")
        p=np.array([tuple(o.matrix_world@v.co) for v in o.data.vertices],float)
        f=np.array([tuple(x.vertices) for x in o.data.polygons],np.int32)
        return p,f
    p,f=extract(source);q,g=extract(target)
    if target.data.uv_layers.get(target_layer):raise ValueError("Refusing to overwrite target UV layer")
    uv=source.data.uv_layers.get(source_layer)
    if uv is None:raise ValueError("Source UV layer missing")
    v=np.array([[tuple(uv.data[i].uv) for i in face.loop_indices] for face in source.data.polygons])
    audit_corner_continuity(f,source_chart,v,tol=continuity_tol)
    out,r=transfer(p,f,source_chart,v,q,g,target_chart,max_distance_m=max_distance_m,normal_dot_min=normal_dot_min)
    audit_corner_continuity(g,target_chart,out,tol=continuity_tol)
    # Materialize Blender float32 and verify continuity again before mutation.
    out=out.astype(np.float32)
    audit_corner_continuity(g,target_chart,out,tol=continuity_tol)
    layer=target.data.uv_layers.new(name=target_layer)
    for i,face in enumerate(target.data.polygons):
        for k,j in enumerate(face.loop_indices):layer.data[j].uv=tuple(out[i,k])
    return layer,r

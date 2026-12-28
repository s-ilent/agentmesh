"""Conservative automatic part/chart correspondence for triangulated meshes.

Blender BVH queries. Target faces that straddle a source seam or have
ambiguous nearest chart samples are rejected rather than inventing seams.
Explicit target part labels restrict the search. No implicit remeshing.
"""
import numpy as np
from mathutils import Vector
from .mesh_inspect import bvh
from .seam_transfer import transfer,audit_corner_continuity

def _mesh(p,f):
    p,f=np.asarray(p,float),np.asarray(f)
    if p.ndim!=2 or p.shape[1]!=3 or not np.isfinite(p).all() or f.ndim!=2 or f.shape[1]!=3 or f.dtype.kind not in "iu" or not len(f) or np.any(f<0) or np.any(f>=len(p)):raise ValueError("Invalid triangle mesh")
    q=p[f];n=np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0]);l=np.linalg.norm(n,axis=1)
    if np.any(l<=1e-16):raise ValueError("Degenerate triangle")
    return p,f,n/l[:,None]

def infer_charts(p,f,charts,tp,tf,*,source_part=None,target_part=None,max_distance_m,ambiguity_m=1e-5,normal_dot_min=.5):
    p,f,sn=_mesh(p,f);tp,tf,tn=_mesh(tp,tf)
    c=np.asarray(charts)
    sp=np.zeros(len(f),int) if source_part is None else np.asarray(source_part)
    dp=np.zeros(len(tf),int) if target_part is None else np.asarray(target_part)
    if c.shape!=(len(f),) or c.dtype.kind not in "iu" or sp.shape!=(len(f),) or dp.shape!=(len(tf),) or not set(dp)<=set(sp):raise ValueError("Invalid chart or part labels")
    if not np.isfinite(max_distance_m+ambiguity_m+normal_dot_min) or max_distance_m<=0 or ambiguity_m<0 or not -1<=normal_dot_min<=1:raise ValueError("Invalid correspondence tolerances")
    trees={}
    for part in sorted(set(dp)):
        ids=np.flatnonzero(sp==part)
        trees[part]=[]
        for chart in sorted(set(c[ids])):
            sel=ids[c[ids]==chart];trees[part].append((chart,sel,bvh(p,f[sel])))
    # Inset samples avoid assigning a shared corner to the wrong side of a
    # seam. Sampled inference is conservative, but not a proof for every
    # point of a target triangle.
    bary=np.array([[1/3,1/3,1/3],[.8,.1,.1],[.1,.8,.1],[.1,.1,.8],
                   [.45,.45,.1],[.45,.1,.45],[.1,.45,.45]])
    out=np.empty(len(tf),dtype=c.dtype);margins=[];distances=[]
    for j,t in enumerate(tf):
        winners=[]
        for x in bary@tp[t]:
            hits=[]
            for chart,sel,tree in trees[dp[j]]:
                loc,_,i,d=tree.find_nearest(Vector(x))
                if i is not None and d<=max_distance_m and sn[sel[i]]@tn[j]>=normal_dot_min:
                    hits.append((float(d),int(chart)))
            hits.sort()
            if not hits:raise ValueError(f"Face {j}: no compatible source chart")
            margin=hits[1][0]-hits[0][0] if len(hits)>1 else None
            if margin is not None and margin<=ambiguity_m:raise ValueError(f"Face {j}: ambiguous source chart")
            winners.append(hits[0][1]);distances.append(hits[0][0])
            if margin is not None:margins.append(margin)
        if len(set(winners))!=1:raise ValueError(f"Face {j}: crosses a source chart seam")
        out[j]=winners[0]
    return out,dict(target_triangles=len(tf),sample_count=len(tf)*len(bary),
                    max_sample_distance_m=max(distances),min_winner_margin_m=min(margins) if margins else None,
                    seam_crossings_certified=False)

def automatic_transfer(p,f,charts,values,tp,tf,*,source_part=None,target_part=None,max_distance_m,ambiguity_m=1e-5,normal_dot_min=.5,continuous=True):
    # Treat each part/chart pair as unique, even if chart labels are reused.
    c=np.asarray(charts);sp=np.zeros(len(f),int) if source_part is None else np.asarray(source_part)
    pairs=sorted(set(zip(sp.tolist(),c.tolist())))
    lookup={k:i+1 for i,k in enumerate(pairs)}
    unique=np.array([lookup[k] for k in zip(sp.tolist(),c.tolist())],int)
    tc,report=infer_charts(p,f,unique,tp,tf,source_part=sp,target_part=target_part,max_distance_m=max_distance_m,
                           ambiguity_m=ambiguity_m,normal_dot_min=normal_dot_min)
    if continuous:audit_corner_continuity(f,unique,values)
    result,r=transfer(p,f,unique,values,tp,tf,tc,max_distance_m=max_distance_m,normal_dot_min=normal_dot_min)
    if continuous:audit_corner_continuity(tf,tc,result.astype(np.float32))
    return result,tc,dict(inference=report,transfer=r,chart_pairs=[list(k) for k in pairs])

def transfer_uv_auto(source,target,*,source_layer="UVMap",target_layer="TransferredUV",source_part=None,target_part=None,max_distance_m,ambiguity_m=1e-5,normal_dot_min=.5):
    from .chartmesh import mesh_charts
    def check(o):
        if o.type!="MESH" or o.mode!="OBJECT" or o.modifiers or o.data.shape_keys or any(len(p.vertices)!=3 for p in o.data.polygons):
            raise ValueError("Expected explicit static triangulated mesh")
    check(source);check(target)
    if target.data.uv_layers.get(target_layer):raise ValueError("Refusing to overwrite UV layer")
    uv,c,f,_=mesh_charts(source,source_layer)
    p=np.array([tuple(source.matrix_world@v.co) for v in source.data.vertices],float)
    q=np.array([tuple(target.matrix_world@v.co) for v in target.data.vertices],float)
    g=np.array([tuple(t.vertices) for t in target.data.polygons],np.int32)
    out,labels,r=automatic_transfer(p,f,c,uv,q,g,source_part=source_part,target_part=target_part,
        max_distance_m=max_distance_m,ambiguity_m=ambiguity_m,normal_dot_min=normal_dot_min)
    # Reject local collapse in transferred UVs
    # (orientation and global overlap remain a separate audit for unique atlases).
    out=out.astype(np.float32)
    area=np.linalg.det(out[:,1:].astype(float)-out[:,:1].astype(float))
    if np.any(abs(area)<1e-14):raise ValueError("Transferred UV triangle collapsed")
    layer=target.data.uv_layers.new(name=target_layer)
    for i,face in enumerate(target.data.polygons):
        for j,li in enumerate(face.loop_indices):layer.data[li].uv=tuple(out[i,j])
    return layer,labels,r

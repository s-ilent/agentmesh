"""Blender evaluated mesh spatial diagnostics; no extra native dependency.

Thickness probes are sampled inward rays, not global minimum wall thickness.
Surface overlaps exclude same-face adjacency by default; containment without
surface contact requires a separate solid or footprint test.
"""
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

def evaluated(obj):
    import bpy
    e=obj.evaluated_get(bpy.context.evaluated_depsgraph_get());m=e.to_mesh()
    try:
        m.calc_loop_triangles()
        p=np.array([tuple(e.matrix_world@v.co) for v in m.vertices],float)
        f=np.array([tuple(t.vertices) for t in m.loop_triangles],np.int32)
        return p,f
    finally:e.to_mesh_clear()

def bvh(p,f):
    p=np.asarray(p,float);f=np.asarray(f,np.int32)
    if p.ndim!=2 or p.shape[1]!=3 or f.ndim!=2 or f.shape[1]!=3 or len(f)==0 or np.any(f<0) or np.any(f>=len(p)) or not np.isfinite(p).all():raise ValueError("Invalid triangle mesh")
    return BVHTree.FromPolygons(p.tolist(),f.tolist(),all_triangles=True)

def thickness(p,f,*,epsilon_m=1e-6,indices=None):
    """Centroid inward rays of selected consistently outward-facing triangles.
    Closed manifold, oriented input required; no guarantee of shortest wall."""
    p=np.asarray(p,float);f=np.asarray(f,np.int32);tree=bvh(p,f)
    if not np.isfinite(epsilon_m) or epsilon_m<=0:raise ValueError("Invalid epsilon")
    from collections import Counter
    if any(n!=2 for n in Counter(tuple(sorted((int(a),int(b)))) for t in f for a,b in zip(t,np.roll(t,-1))).values()):
        raise ValueError("Expected closed manifold mesh")
    q=p[f];norm=np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0]);length=np.linalg.norm(norm,axis=1)
    if np.any(length<=1e-15):raise ValueError("Degenerate face")
    norm/=length[:,None]
    volume=np.einsum("ij,ij->i",q[:,0],np.cross(q[:,1],q[:,2])).sum()/6
    if volume<=0:raise ValueError("Expected outward orientation")
    records=[]
    for i in (range(len(f)) if indices is None else indices):
        c=q[i].mean(0);direction=-norm[i]
        loc,n,j,d=tree.ray_cast(Vector(c+direction*epsilon_m),Vector(direction))
        if j is None or j==i:records.append(dict(triangle=int(i),distance_m=None,hit_triangle=None))
        else:records.append(dict(triangle=int(i),distance_m=float(d+epsilon_m),hit_triangle=int(j)))
    hits=[x["distance_m"] for x in records if x["distance_m"] is not None]
    return dict(samples=records,hit_count=len(hits),miss_count=len(records)-len(hits),
                min_sampled_m=min(hits) if hits else None,median_sampled_m=float(np.median(hits)) if hits else None)

def overlaps(p,f,other_p=None,other_f=None):
    a=bvh(p,f);f=np.asarray(f,np.int32)
    if other_p is None:
        pairs=sorted({tuple(sorted((i,j))) for i,j in a.overlap(a) if i!=j and not set(f[i])&set(f[j])})
    else:pairs=sorted(set(a.overlap(bvh(other_p,other_f))))
    return dict(triangle_pairs=[list(q) for q in pairs],pair_count=len(pairs),
                containment_checked=False)

def transfer(source_p,source_f,source_values,target_points,*,max_distance_m):
    """Nearest triangle interpolation of vertex attributes (scalar/vector).
    Returns explicit source face/barycentric/distance; rejects distant targets.
    Does not infer seam correspondence or normalize transferred normals."""
    p=np.asarray(source_p,float);f=np.asarray(source_f,np.int32)
    values=np.asarray(source_values,float);targets=np.asarray(target_points,float)
    if values.ndim not in (1,2) or len(values)!=len(p) or targets.ndim!=2 or targets.shape[1]!=3 or not np.isfinite(values).all() or not np.isfinite(targets).all() or not np.isfinite(max_distance_m) or max_distance_m<0:raise ValueError("Invalid transfer arrays")
    tree=bvh(p,f);out=[];records=[]
    for t in targets:
        loc,n,i,d=tree.find_nearest(Vector(t))
        if i is None or d>max_distance_m:raise ValueError("Target outside transfer tolerance")
        a,b,c=p[f[i]];uv=np.linalg.lstsq(np.column_stack((b-a,c-a)),np.array(loc)-a,rcond=None)[0]
        w=np.r_[1-uv.sum(),uv]
        if min(w)<-1e-5 or max(w)>1+1e-5:raise ValueError("Invalid nearest-point barycentric")
        out.append(w@values[f[i]])
        records.append(dict(triangle=int(i),barycentric=w.tolist(),distance_m=float(d)))
    return np.asarray(out),records

def angle_defect(p,f):
    """Discrete integrated Gaussian curvature (radians) at welded vertices.
    Boundary uses pi rather than 2*pi. Not curvature density."""
    from collections import Counter
    p=np.asarray(p,float);f=np.asarray(f,np.int32);bvh(p,f)
    edges=Counter(tuple(sorted((int(a),int(b)))) for t in f for a,b in zip(t,np.roll(t,-1)))
    if any(n>2 for n in edges.values()):raise ValueError("Nonmanifold edges")
    boundary={v for e,n in edges.items() if n==1 for v in e}
    total=np.zeros(len(p))
    for k in range(3):
        a=p[f[:,(k+1)%3]]-p[f[:,k]]
        b=p[f[:,(k+2)%3]]-p[f[:,k]]
        den=np.linalg.norm(a,axis=1)*np.linalg.norm(b,axis=1)
        if np.any(den<=1e-20):raise ValueError("Degenerate face")
        theta=np.arccos(np.clip(np.einsum("ij,ij->i",a,b)/den,-1,1))
        np.add.at(total,f[:,k],theta)
    if len(np.unique(f))!=len(p):raise ValueError("Unused vertices")
    target=np.array([np.pi if i in boundary else 2*np.pi for i in range(len(p))])
    return target-total

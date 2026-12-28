"""Sampled explicit feature preservation gates for remesh candidates.

Detect boundary/sharp edges and compare the feature sets in both directions.
Feature polylines may also be supplied explicitly (holes, creases, seams).
Not a feature-constrained remeshing algorithm, and not an exact Hausdorff bound.
"""
import numpy as np

def sharp_segments(p,f,*,angle_deg=35.,include_boundary=True):
    p,f=np.asarray(p,float),np.asarray(f)
    if p.ndim!=2 or p.shape[1]!=3 or not np.isfinite(p).all() or f.ndim!=2 or f.shape[1]!=3 or f.dtype.kind not in "iu" or not len(f) or np.any(f<0) or np.any(f>=len(p)):raise ValueError("Invalid mesh")
    if not np.isfinite(angle_deg) or not 0<angle_deg<180:raise ValueError("Invalid feature angle")
    q=p[f];n=np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0]);l=np.linalg.norm(n,axis=1)
    if np.any(l<=1e-16):raise ValueError("Degenerate face")
    n/=l[:,None];edges={}
    for i,t in enumerate(f):
        for a,b in zip(t,np.roll(t,-1)):edges.setdefault(tuple(sorted((int(a),int(b)))),[]).append(i)
    out=[]
    for edge,ids in sorted(edges.items()):
        if len(ids)>2:raise ValueError("Nonmanifold feature mesh")
        if (len(ids)==1 and include_boundary) or (len(ids)==2 and n[ids[0]]@n[ids[1]]<np.cos(np.deg2rad(angle_deg))):out.append(edge)
    return p[np.asarray(out,int)].reshape(-1,2,3)

def compare(source,candidate,*,max_error_m,spacing_m):
    a,b=np.asarray(source,float),np.asarray(candidate,float)
    if any(x.ndim!=3 or x.shape[1:]!=(2,3) or not np.isfinite(x).all() for x in (a,b)) or not np.isfinite(max_error_m+spacing_m) or max_error_m<0 or spacing_m<=0:raise ValueError("Invalid feature comparison")
    if not len(a) and not len(b):return dict(source_segments=0,candidate_segments=0,max_sampled_error_m=0.,passes=True)
    if not len(a) or not len(b):raise ValueError("Feature set disappeared or appeared")
    def directed(x,y):
        length=np.linalg.norm(x[:,1]-x[:,0],axis=1)
        n=np.maximum(1,np.ceil(length/spacing_m).astype(int))
        if n.sum()>250000:raise ValueError("Feature sample budget exceeded")
        q=np.concatenate([s[0]+np.linspace(0,1,k+1)[:,None]*(s[1]-s[0]) for s,k in zip(x,n)])
        d=y[:,1]-y[:,0];dd=np.einsum("ij,ij->i",d,d)
        if np.any(dd<=1e-24):raise ValueError("Zero feature segment")
        results=[]
        # Limit working memory even for large edge sets.
        chunk=max(1,min(128,500000//len(y)))
        for i in range(0,len(q),chunk):
            w=q[i:i+chunk,None]-y[None,:,0]
            t=np.clip(np.einsum("ijk,jk->ij",w,d)/dd,0,1)
            results.extend(np.sqrt(np.min(np.sum((w-t[:,:,None]*d)**2,axis=2),axis=1)))
        return dict(samples=len(q),max_m=float(max(results)),p95_m=float(np.quantile(results,.95)))
    ab,ba=directed(a,b),directed(b,a);m=max(ab["max_m"],ba["max_m"])
    if m>max_error_m:raise ValueError("Feature preservation budget exceeded")
    return dict(source_segments=len(a),candidate_segments=len(b),source_to_candidate=ab,candidate_to_source=ba,max_sampled_error_m=m,passes=True)

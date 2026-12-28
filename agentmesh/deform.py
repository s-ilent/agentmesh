"""Host constrained surface deformation via SciPy sparse harmonic solve.

Solves displacement, not positions, with exact vertex handles and pins.
Uniform graph Laplacian, not an ARAP or volumetric elasticity solver.
"""
import numpy as np
from scipy.sparse import coo_matrix,diags
from scipy.sparse.csgraph import connected_components
from scipy.sparse.linalg import spsolve

def harmonic(vertices,faces,handles,*,pins=(),max_displacement_m=None):
    p=np.asarray(vertices,float);f=np.asarray(faces)
    if p.ndim!=2 or p.shape[1]!=3 or len(p)<3 or not np.isfinite(p).all() or f.ndim!=2 or f.shape[1]!=3 or f.dtype.kind not in "iu" or not len(f) or np.any(f<0) or np.any(f>=len(p)):
        raise ValueError("Invalid triangulated mesh")
    n=len(p)
    edges=np.unique(np.sort(np.concatenate([f[:,[0,1]],f[:,[1,2]],f[:,[2,0]]]),axis=1),axis=0)
    if np.any(edges[:,0]==edges[:,1]):raise ValueError("Degenerate face")
    i,j=edges.T
    A=coo_matrix((np.ones(2*len(i)),(np.r_[i,j],np.r_[j,i])),shape=(n,n)).tocsr()
    L=diags(np.asarray(A.sum(axis=1)).ravel())-A
    fixed={}
    for k in pins:
        if type(k) not in (int,np.int32,np.int64) or not 0<=k<n:raise ValueError("Invalid pin")
        fixed[int(k)]=np.zeros(3)
    for k,v in handles.items():
        if type(k) not in (int,np.int32,np.int64) or not 0<=k<n or k in fixed:raise ValueError("Invalid or conflicting handle")
        d=np.asarray(v,float)
        if d.shape!=(3,) or not np.isfinite(d).all():raise ValueError("Invalid handle displacement")
        fixed[int(k)]=d
    if not fixed:raise ValueError("At least one constraint required")
    k=np.array(sorted(fixed));free=np.setdiff1d(np.arange(n),k)
    count,labels=connected_components(A,directed=False)
    if set(labels[k])!=set(range(count)):raise ValueError("Unconstrained connected component")
    d=np.zeros_like(p);d[k]=[fixed[x] for x in k]
    if len(free):d[free]=spsolve(L[free][:,free],-(L[free][:,k]@d[k]))
    if not np.isfinite(d).all():raise ValueError("Invalid harmonic solve")
    maxd=float(np.linalg.norm(d,axis=1).max())
    if max_displacement_m is not None and (not np.isfinite(max_displacement_m) or max_displacement_m<0 or maxd>max_displacement_m+1e-10):
        raise ValueError("Deformation exceeds displacement budget")
    q=p+d
    def normals(v):t=v[f];return np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])
    a,b=normals(p),normals(q);na=np.linalg.norm(a,axis=1);nb=np.linalg.norm(b,axis=1)
    if np.any(na<1e-16) or np.any(nb<1e-16):raise ValueError("Degenerate source or target triangle")
    dot=np.einsum("ij,ij->i",a,b)/(na*nb)
    if np.any(dot<=0):raise ValueError("Triangle normal reversal or >=90 degree rotation")
    return q,dict(max_displacement_m=maxd,handle_error_m=float(np.max(abs(d[k]-np.array([fixed[x] for x in k])))),
                  min_area_ratio=float((nb/na).min()),max_area_ratio=float((nb/na).max()),
                  max_normal_rotation_deg=float(np.degrees(np.arccos(np.clip(dot,-1,1))).max()),
                  free_residual=float(np.max(abs((L@d)[free]))) if len(free) else 0.,
                  self_intersection_checked=False)

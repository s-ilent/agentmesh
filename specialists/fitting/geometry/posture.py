"""Transport existing anatomical controls into a posed or morphed body surface.
The deformed body must have the same topology as its unmodified body.
"""
import numpy as np
from scipy.spatial import cKDTree
import trimesh

def transport_controls(controls, vertices, triangles, deformed, selected=None,k=24):
    c=np.asarray(controls,float);v=np.asarray(vertices,float);d=np.asarray(deformed,float)
    if v.shape!=d.shape:raise ValueError('Body topology must match')
    sel=np.ones(len(c),bool) if selected is None else np.asarray(selected,bool)
    result=c.copy()
    if not sel.any():return result
    t=v[triangles];n=min(k,len(t));ix=cKDTree(t.mean(1)).query(c[sel],k=n)[1].reshape(-1,n)
    q=trimesh.triangles.closest_point(t[ix.ravel()],np.repeat(c[sel],n,axis=0)).reshape(-1,n,3)
    j=np.linalg.norm(q-c[sel,None],axis=2).argmin(1);i=np.arange(len(j));faces=triangles[ix[i,j]]
    weights=trimesh.triangles.points_to_barycentric(v[faces],q[i,j]);result[sel]+=np.einsum('ni,nij->nj',weights,(d-v)[faces]);return result

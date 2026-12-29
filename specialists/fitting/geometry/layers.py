"""Preserve relative clothing layers with smooth, local rigid host transport.
All coordinates metres, shared rest pose. Does not modify topology or UVs.
"""
import numpy as np
from scipy.spatial import cKDTree
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

def islands(v,faces,tolerance=1e-6):
    _,inv=np.unique(np.round(v/tolerance).astype(np.int64),axis=0,return_inverse=True)
    e=inv[faces[:,[0,1,2,0]]];i=e[:,:3].ravel();j=e[:,1:].ravel()
    _,lab=connected_components(coo_matrix((np.ones(len(i)),(i,j)),shape=(inv.max()+1,)*2),directed=False)
    return lab[inv]

def host_transport(points,host,target,k=32,rotate=True):
    """Moving weighted local rigid transform, avoids per-triangle jumps at seams."""
    # Deduplicate split verts to avoid biasing a seam.
    _,i=np.unique(np.round(host/1e-6).astype(np.int64),axis=0,return_index=True);host=host[i];target=target[i]
    d,idx=cKDTree(host).query(points,k=min(k,len(host)))
    w=np.exp(-.5*(d/np.maximum(d[:,[-1]]*.6,.004))**2);w/=w.sum(1)[:,None]
    x=host[idx];y=target[idx];a=np.einsum('ni,nij->nj',w,x);b=np.einsum('ni,nij->nj',w,y)
    if not rotate:return points-a+b,d[:,0]
    cov=np.einsum('nki,nkj,nk->nij',x-a[:,None],y-b[:,None],w)
    u,s,vt=np.linalg.svd(cov);fix=np.repeat(np.eye(3)[None],len(points),axis=0);fix[:,2,2]=np.linalg.det(u@vt);R=u@fix@vt
    return np.einsum('ni,nij->nj',points-a,R)+b,d[:,0]

def layer_fit(v,faces,pred,host_labels=None,blend=1.,max_distance=.035,rotate=True):
    """Transport detached nearby islands from designated host. Default largest island.
    Long hanging pieces and other distant regions keep their original field fit.
    """
    lab=islands(v,faces);counts=np.bincount(lab)
    host=np.isin(lab,[counts.argmax()] if host_labels is None else host_labels)
    p=pred.copy();ix=~host
    if not ix.any():return p,host
    q,d=host_transport(v[ix],v[host],pred[host],rotate=rotate)
    a=blend*np.clip((max_distance-d)/(.5*max_distance),0,1);a=a*a*(3-2*a)
    p[ix]=pred[ix]*(1-a[:,None])+q*a[:,None]
    return p,host

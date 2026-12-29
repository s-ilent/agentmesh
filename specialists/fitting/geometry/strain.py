"""Weld-aware hard edge strain guard; independent anatomical reference lengths."""
import numpy as np
from scipy.spatial import cKDTree
class EdgeStrain:
 def __init__(self,source,faces,reference=None,lower=.8,upper=1.25,tolerance=1e-6):
  if not 0<lower<=1<=upper:raise ValueError('Invalid strain interval')
  self.source=np.asarray(source,float);self.faces=np.asarray(faces,int)
  _,self.first,self.inv=np.unique(np.round(self.source/tolerance).astype(np.int64),axis=0,return_index=True,return_inverse=True);self.n=len(self.first);self.count=np.bincount(self.inv)
  f=self.inv[self.faces];e=np.unique(np.sort(f[:,[0,1,1,2,2,0]].reshape(-1,2),axis=1),axis=0);self.edges=e[e[:,0]!=e[:,1]];self.i,self.j=self.edges.T
  self.degree=np.maximum(1,np.bincount(np.r_[self.i,self.j],minlength=self.n));ref=self.source if reference is None else np.asarray(reference,float)
  if ref.ndim==1:self.length=ref.copy()
  else:
   ref=self.weld(ref);self.length=np.linalg.norm(ref[self.j]-ref[self.i],axis=1)
  if self.length.shape!=(len(self.edges),) or not np.isfinite(self.length).all() or np.any(self.length<=0):raise ValueError('Invalid reference lengths')
  self.lower=lower;self.upper=upper
 def weld(self,v):return np.column_stack([np.bincount(self.inv,weights=np.asarray(v)[:,k],minlength=self.n)/self.count for k in range(3)])
 def ratio(self,v):
  if np.asarray(v).shape!=self.source.shape or not np.isfinite(v).all():raise ValueError('Expected finite candidate vertices matching source')
  p=self.weld(v);return np.linalg.norm(p[self.j]-p[self.i],axis=1)/self.length
 def stats(self,v,tol=1e-5):
  r=self.ratio(v);return dict(min=float(r.min()),max=float(r.max()),p01=float(np.quantile(r,.01)),p99=float(np.quantile(r,.99)),edges=len(r),violations=int(((r<self.lower-tol)|(r>self.upper+tol)).sum()))
 def project(self,p,iterations=100,relax=1.5):
  p=np.asarray(p,float).copy();i,j=self.i,self.j;low=self.length*self.lower;high=self.length*self.upper
  if p.shape!=(self.n,3) or not np.isfinite(p).all():raise ValueError('Expected welded positions')
  for _ in range(iterations):
   d=p[j]-p[i];l=np.linalg.norm(d,axis=1);err=l-np.clip(l,low,high)
   if np.max(np.abs(err)/self.length)<1e-6:break
   move=d*(.5*err/np.maximum(l,1e-15))[:,None]
   for k in range(3):p[:,k]+=relax*(np.bincount(i,weights=move[:,k],minlength=self.n)-np.bincount(j,weights=move[:,k],minlength=self.n))/self.degree
  return p
 def require(self,v,tol=1e-5):
  s=self.stats(v,tol)
  if s['violations']:raise ValueError(f'Edge strain gate failed: {s}')
  return s

def anatomical_lengths(guard,source_controls,target_controls,sigma=.065):
 """Smooth local affine anatomy (96 nearby controls, ridge regularization, bounded principal scales)."""
 a=np.asarray(source_controls,float);b=np.asarray(target_controls,float);v=guard.weld(guard.source);i,j=guard.i,guard.j;mid=(v[i]+v[j])*.5
 d,ix=cKDTree(a).query(mid,k=min(96,len(a)));x=a[ix];y=b[ix];w=np.exp(-.5*(d/sigma)**2);w/=w.sum(1,keepdims=True)
 x-=np.einsum('nk,nki->ni',w,x)[:,None];y-=np.einsum('nk,nki->ni',w,y)[:,None]
 cov=np.einsum('nk,nki,nkj->nij',w,x,x);cross=np.einsum('nk,nki,nkj->nij',w,x,y-x);ridge=np.eye(3)*(.008**2)
 J=np.eye(3)+np.linalg.solve(cov+ridge,cross);u,s,vt=np.linalg.svd(J);J=(u*np.clip(s,.55,1.8)[:,None,:])@vt
 return np.linalg.norm(np.einsum('ni,nij->nj',v[j]-v[i],J),axis=1)

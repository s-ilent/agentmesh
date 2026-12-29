"""Reusable weight transfer helpers from the original fitting kit.
The SciPy fallback is not the upstream intrinsic robust Laplacian.
"""
import numpy as np, scipy.sparse as sp, scipy.sparse.linalg as sl
from scipy.spatial import cKDTree
from scipy.sparse.csgraph import connected_components
from scipy.spatial.transform import Rotation
import trimesh, sys, os
from pathlib import Path
from fbx import read,meshdata,name
# Optional official backend; never silently fall back if requested.
NATIVE = None
if os.environ.get('RWT_SOURCE'):
 sys.path.insert(0, os.environ['RWT_SOURCE'])
 import weighttransfer as NATIVE
 if not NATIVE.available(): raise RuntimeError(NATIVE.load_error)


def norm(v):return v/np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1e-20)
def weights(m):
 w=np.zeros((len(m['v']),len(m['clusters'])))
 for j,c in enumerate(m['clusters']):np.add.at(w[:,j],c[3],c[4])
 return normalize(w)
def normalize(w):return w/np.maximum(w.sum(1,keepdims=True),1e-20)
def top4(w):
 out=np.zeros_like(w);i=np.argsort(-w,axis=1,kind='stable')[:,:4];np.put_along_axis(out,i,np.take_along_axis(w,i,axis=1),axis=1);return normalize(out)
def world(v,zup):return v[:,[0,2,1]]*np.array([1,1,-1]) if zup else v.copy()
def normals(v,f):
 n=np.zeros_like(v);a=np.cross(v[f[:,1]]-v[f[:,0]],v[f[:,2]]-v[f[:,0]])
 for i in range(3):np.add.at(n,f[:,i],a)
 return norm(n)
class Surface:
 def __init__(self,v,f):
  self.v=v;self.n=normals(v,f); tri=v[f]; ok=np.linalg.norm(np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]),axis=1)>1e-12;self.f=f[ok];self.tri=tri[ok];self.center=self.tri.mean(1);self.rad=np.linalg.norm(self.tri-self.center[:,None],axis=2).max(1);self.tree=cKDTree(self.center); self.vertex=cKDTree(v)
 def query(self,p):
  # Approximate nearest-triangle search using 32 nearest centroids .
  ids=self.tree.query(p,k=min(32,len(self.tri)))[1];out=[]
  for start in range(0,len(p),512):
   end=min(start+512,len(p)); ix=ids[start:end].reshape(-1); pi=np.repeat(np.arange(start,end),ids.shape[1]); closest=trimesh.triangles.closest_point(self.tri[ix],p[pi]); ds=np.einsum('ij,ij->i',closest-p[pi],closest-p[pi]); idx=np.arange(end-start)*ids.shape[1]+ds.reshape(end-start,-1).argmin(1);out.append((ix[idx],closest[idx],ds[idx]))
  ix,q,ds=[np.concatenate([x[i] for x in out]) for i in range(3)]; tri=self.tri[ix];b=trimesh.triangles.points_to_barycentric(tri,q);b=np.clip(b,0,1);b=normalize(b);f=self.f[ix];n=norm(np.einsum('ij,ijk->ik',b,self.n[f]));return f,b,q,n,np.sqrt(ds)
def lap(v,f):
 # ordinary cotan Laplacian with positive lumped mass (not upstream intrinsic robust Laplacian)
 n=len(v);tri=v[f];area=np.linalg.norm(np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]),axis=1); good=area>1e-12; f=f[good];tri=tri[good];area=area[good]; mass=np.zeros(n)
 for i in range(3):np.add.at(mass,f[:,i],area/6)
 rows=[];cols=[];vals=[]
 for i in range(3):
  j=(i+1)%3;k=(i+2)%3;cot=np.einsum('ij,ij->i',tri[:,j]-tri[:,i],tri[:,k]-tri[:,i])/area/2; a=f[:,j];b=f[:,k];rows.extend([a,b]);cols.extend([b,a]);vals.extend([cot,cot])
 A=sp.coo_matrix((np.concatenate(vals),(np.concatenate(rows),np.concatenate(cols))),shape=(n,n)).tocsr();A.eliminate_zeros();L=sp.diags(np.asarray(A.sum(1)).ravel())-A
 return L, mass,A

def inpaint(v,f,matched,known,old):
 L,m,A=lap(v,f);ncomp,labels=connected_components(A,directed=False);anch=np.bincount(labels,weights=matched,minlength=ncomp)>0;unanch=~anch[labels];fixed=matched|unanch|(m<=0);w=known.copy();w[unanch|(m<=0)]=old[unanch|(m<=0)];u=np.flatnonzero(~fixed);k=np.flatnonzero(fixed)
 if len(u):
  Q=(L+L@sp.diags(1/np.maximum(m,1e-12))@L).tocsc();w[u]=sl.spsolve(Q[u][:,u].tocsc(),-(Q[u][:,k]@w[k]))
 if not np.isfinite(w).all():raise ValueError('nonfinite inpaint')
 w=np.maximum(w,0);bad=w.sum(1)<1e-12;w[bad]=old[bad];return normalize(w),unanch

def map_body(body,garment):
 names=[c[0] for c in garment['clusters']];old=weights(garment);bw=weights(body);out=np.zeros((len(bw),len(names)));bn={c[1]:c[0] for c in body['clusters']}; parents=body['parents']; unmapped=[]
 for j,c in enumerate(body['clusters']):
  nm=c[0];bid=c[1]; found=None
  while bid in body['objects']:
   nm=name(body['objects'][bid]);
   if nm in names:found=names.index(nm);break
   pp=[p for p in parents.get(bid,[]) if p in body['objects'] and body['objects'][p].name=='Model'];
   if not pp:break
   bid=pp[0]
  if found is not None:out[:,found]+=bw[:,j]
  else:unmapped.append(c[0])
 return normalize(out), np.array([n in {c[0] for c in body['clusters']} for n in names]),unmapped

def deforms(m,body,angles):
 # articulated world-pivot rotations, using target skeleton for shared joints and donor parents for auxiliaries
 def lookup(mesh):
  O=mesh['objects'];ret={};links={c[0]:c[5][:3,3] for c in mesh['clusters']};
  for i,o in O.items():
   if o.name!='Model':continue
   nm=name(o); pp=[p for p in mesh['parents'].get(i,[]) if p in O and O[p].name=='Model'];ret[nm]=(name(O[pp[0]]) if pp else None,links.get(nm))
  return ret
 lookup_m=lookup(m);lookup_b=lookup(body);lookup_m.update(lookup_b);cache={}
 def rec(n,seen=()):
  if n in cache:return cache[n]
  if n in seen or n not in lookup_m:return np.eye(4)
  parent,j=lookup_m[n];p=rec(parent,seen+(n,)) if parent else np.eye(4);a=angles.get(n)
  if a is not None and j is not None:
   R=Rotation.from_rotvec(np.deg2rad(a)).as_matrix();M=np.eye(4);M[:3,:3]=R;M[:3,3]=j-R@j;p=p@M
  cache[n]=p;return p
 return np.array([rec(c[0]) for c in m['clusters']])
def skin(v,w,T):return np.einsum('vb,bkj,vj->vk',w,T[:,:3,:3],v)+w@T[:,:3,3]
def maskbody(body,p):
 v=body['v'].copy(); masks=dict(zip(p['masks'],p.get('maskWeights',[100]*len(p['masks'])))); O=body['objects'];ch=body['children'];found=[]
 for x in ch[body['geo'].p[0]]:
  if O[x].name=='Deformer' and O[x].p[2]=='BlendShape':
   for y in ch[x]:
    n=name(O[y]);a=masks.get(n,0)/100
    if not a:continue
    for z in ch[y]:
     s=O[z];v[s.val('Indexes')]+=s.val('Vertices').reshape(-1,3)*a;found.append(n)
 return world(v,True),found

def metric(s,v,region):
 f,b,q,n,d=s.query(v); sd=np.einsum('ij,ij->i',v-q,n); bad=(sd<-.0015)&(d<.035);return int(bad.sum()),float((-sd[bad]).sum()*1000),int((bad&region).sum())

"""Reusable static garment fitting from paired anatomical controls (metres, Y up).
No avatar or garment names are required. Requires numpy and scipy.
"""
import numpy as np
from scipy.interpolate import RBFInterpolator
from scipy.spatial import cKDTree

class BodyField:
    def __init__(self, source, target, smoothing=.004, ankle=.12, shaft=.22, foot_sample_max=.155):
        self.a=np.asarray(source,dtype=float); self.b=np.asarray(target,dtype=float)
        if self.a.shape!=self.b.shape or self.a.ndim!=2 or self.a.shape[1]!=3 or len(self.a)<4 or not np.isfinite(self.a).all() or not np.isfinite(self.b).all():
            raise ValueError('Expected paired finite Nx3 anatomical landmarks')
        _,i=np.unique(self.a,axis=0,return_index=True);self.a=self.a[i];self.b=self.b[i]
        if np.linalg.matrix_rank(self.a-self.a.mean(0))<3:raise ValueError('Landmarks must span 3D')
        self.rbf=RBFInterpolator(self.a,self.b-self.a,kernel='thin_plate_spline',smoothing=smoothing)
        self.tree=cKDTree(self.a);self.ankle=ankle;self.shaft=shaft;self.foot_sample_max=foot_sample_max
        if not shaft>ankle:raise ValueError('Shaft threshold must exceed ankle')
    @classmethod
    def load(cls,path,**kwargs):
        with np.load(path,allow_pickle=False) as f:
            defaults={k:float(f[k]) for k in ('ankle','shaft','foot_sample_max') if k in f};defaults.update({k:v for k,v in kwargs.items() if v is not None});return cls(f['source'],f['target'],float(f['smoothing']) if 'smoothing' in f else .004,**defaults)
    def raw(self,v):
        v=np.asarray(v,dtype=float);return v+self.rbf(v)
    def offset(self,v):
        v=np.asarray(v,dtype=float);d,i=self.tree.query(v,k=min(24,len(self.a)));w=np.exp(-.5*(d/np.maximum(d[:,[-1]]*.55,.006))**2);w/=w.sum(1)[:,None];return v+np.sum(w[:,:,None]*(self.b-self.a)[i],axis=1)
    def foot(self,v,shaft_mode='rbf'):
        v=np.asarray(v,dtype=float);p=self.raw(v)
        for side in (-1,1):
            sel=(self.a[:,0]*side>0)&(self.a[:,1]<self.foot_sample_max);ix=v[:,0]*side>0
            if not ix.any():continue
            if sel.sum()<4:raise ValueError('Insufficient foot control points')
            a,b=self.a[sel],self.b[sel];ac,bc=a.mean(0),b.mean(0);x,y=a-ac,b-bc
            scale=np.sqrt(np.sum(y*y)/np.sum(x*x));rigid=(v[ix]-ac)*scale+bc
            h=np.clip((v[ix,1]-self.ankle)/(self.shaft-self.ankle),0,1);h=h*h*(3-2*h)
            upper=self.offset(v[ix]) if shaft_mode=='offset' else p[ix]
            p[ix]=rigid*(1-h[:,None])+upper*h[:,None]
        return p
    def fit(self,v,policy='fitted',blend=None):
        """Policy controls how much of the body deformation transfers into cloth.
        Fitted follows RBF; loose preserves clearance; shoes/boots protect soles.
        Accessories default to fitted unless a host deformation is provided separately.
        """
        if policy in ('fitted','accessory'):return self.raw(v)
        if policy in ('loose','layered'):
            a=(1. if policy=='loose' else .5) if blend is None else blend
            return (1-a)*self.raw(v)+a*self.offset(v)
        if policy in ('shoe','boot','boot_offset'):
            a=(.5 if policy=='shoe' else 1.) if blend is None else blend
            return (1-a)*self.raw(v)+a*self.foot(v,'offset' if policy=='boot_offset' else 'rbf')
        raise ValueError('Unknown fitting policy: '+str(policy))

    def fit_bounded(self, v, faces, policy='fitted', lower=.8, upper=1.25, iterations=2000):
        """Optional strain-gated fit; never return a candidate failing the edge interval.
        For collision-aware fitting, reuse EdgeStrain.project in each solver iteration
        and call EdgeStrain.require after the last geometry change.
        """
        from strain import EdgeStrain, anatomical_lengths
        source=EdgeStrain(v,faces)
        reference=anatomical_lengths(source,self.a,self.b)
        guard=EdgeStrain(v,faces,reference,lower,upper)
        p=guard.project(guard.weld(self.fit(v,policy)),iterations=iterations)[guard.inv]
        guard.require(p)
        return p

def compose_controls(common_source, common_target, other_source, other_target, tolerance=1e-5):
    """Match identical canonical anatomical samples, NOT closest garment vertices.
    Only controls genuinely shared by both fields are used; no chained RBF resampling.
    """
    d,i=cKDTree(common_source).query(other_source);good=d<=tolerance
    if good.sum()<4:raise ValueError('Not enough common canonical landmarks')
    return other_target[good],common_target[i[good]]

def replace_obj_vertices(src,dst,field,policy,*,bounded=False,lower=.8,upper=1.25):
    from pathlib import Path
    lines=Path(src).read_text().splitlines(keepends=True);i=[n for n,l in enumerate(lines) if l.split()[:1]==['v']];v=np.array([[float(x) for x in lines[n].split()[1:4]] for n in i])
    if bounded:
        faces=[]
        seen=0
        for line in lines:
            tokens=line.split()
            if tokens[:1]==['v']: seen+=1
            if tokens[:1]==['f']:
                if len(tokens)!=4: raise ValueError('Bounded OBJ fitting requires triangulated faces')
                indices=[int(c.split('/')[0]) for c in tokens[1:]]
                faces.append([j-1 if j>0 else seen+j for j in indices])
        if not faces or min(min(f) for f in faces)<0 or max(max(f) for f in faces)>=len(v):
            raise ValueError('Invalid triangulated OBJ faces')
        p=field.fit_bounded(v,np.asarray(faces),policy,lower,upper)
    else:
        p=field.fit(v,policy)
    # OBJ normal vectors are not valid after deformation; regenerate on import.
    for j,q in zip(i,p):
        tail=lines[j].split()[4:];lines[j]='v '+' '.join(f'{x:.9f}' for x in q)+(' '+' '.join(tail) if tail else '')+'\n'
    if any(l.split()[:1]==['vn'] for l in lines):
        # Strip stale normal references, preserve face indices and UV indices.
        for j,l in enumerate(lines):
            if l.split()[:1]==['vn']:lines[j]=''
            elif l.split()[:1]==['f']:
                corners=[]
                for c in l.split()[1:]:
                    parts=c.split('/');corners.append('/'.join(parts[:2]).rstrip('/'))
                lines[j]='f '+' '.join(corners)+'\n'
    Path(dst).write_text(''.join(lines))

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('field');p.add_argument('source_obj');p.add_argument('output_obj');p.add_argument('--policy',choices=['fitted','loose','layered','accessory','shoe','boot','boot_offset'],default='fitted');p.add_argument('--ankle',type=float,default=None);p.add_argument('--shaft',type=float,default=None);p.add_argument('--foot-sample-max',type=float,default=None);p.add_argument('--bounded',action='store_true',help='Require final anatomy-normalized edge strain bounds');p.add_argument('--lower',type=float,default=.8);p.add_argument('--upper',type=float,default=1.25);a=p.parse_args();replace_obj_vertices(a.source_obj,a.output_obj,BodyField.load(a.field,ankle=a.ankle,shaft=a.shaft,foot_sample_max=a.foot_sample_max),a.policy,bounded=a.bounded,lower=a.lower,upper=a.upper)

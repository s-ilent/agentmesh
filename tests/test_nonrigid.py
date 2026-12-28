"""Nonrigid fitting of independent triangulations, partial observations and parts."""
import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np
from agentmesh.nonrigid import fit

def grid(n=9):
    p=np.array([[i*.08/(n-1),j*.08/(n-1),0.] for j in range(n) for i in range(n)])
    f=np.array([tri for j in range(n-1) for i in range(n-1) for k in [j*n+i] for tri in [[k,k+1,k+n+1],[k,k+n+1,k+n]]])
    return p,f

def fixture():
    p,f=grid();t,g=grid(11);t[:,2]=.009*np.sin(t[:,0]/.08*np.pi)*np.sin(t[:,1]/.08*np.pi)
    settings=dict(max_correspondence_m=.02,max_distance_m=.0015,max_move_m=.02,max_edge_strain=.2,pins=[0,8,72,80],iterations=20,rigidity=.2,reverse_samples=128,validation_samples=128)
    return p,f,t,g,settings

def run():
    p,f,t,g,s=fixture();q,r=fit(p,f,t,g,**s)
    assert np.array_equal(q[s['pins']],p[s['pins']]) and len(q)==len(p)
    assert r['final'][0]['source_to_target']['rms_m']<.0002 and r['final'][0]['target_to_source']['rms_m']<.0002
    # Partial observation of a tilted upper half; the unobserved region is
    # not collapsed to the observation boundary. Keep lower edge pinned.
    t2=p[36:].copy();g2=f[np.min(f,axis=1)>=36]-36;t2[:,2]=.007*(t2[:,1]-.04)/.04
    opts={**s,'pins':list(range(9)),'mode':'partial','rigidity':.3,'iterations':25,'max_distance_m':.001}
    a,partial=fit(p,f,t2,g2,**opts)
    assert np.array_equal(a[:9],p[:9]) and partial['final'][0]['target_to_source']['coverage']==1
    assert partial['final'][0]['source_to_target']['coverage']<.8 and a[:,1].min()==0
    # Two close parallel sheets, opposite desired offsets. Explicit part
    # labels prevent nearest-surface matching to the neighbouring sheet.
    z=.003;pp=np.r_[p,p+[0,0,z]];ff=np.r_[f,f+len(p)]
    tt=np.r_[p+[0,0,.001],p+[0,0,z-.001]];labels=np.r_[np.zeros(len(f),int),np.ones(len(f),int)]
    b,parts=fit(pp,ff,tt,ff,**{**s,'pins':[],'source_parts':labels,'target_parts':labels,'max_distance_m':.0002,'max_correspondence_m':.006,'iterations':15,'rigidity':.3})
    assert np.max(abs(b-tt))<1e-7
    # Large known attachment displacement: harmonic initialization avoids
    # invalid abrupt movement of only the explicitly constrained vertex.
    c,handles=fit(p,f,p+[0,0,.003],f,**{**s,'pins':[],'handles':{0:[0,0,.003]},'max_distance_m':.0005})
    assert np.array_equal(c[0],[0,0,.003]) and np.max(abs(c-(p+[0,0,.003])))<1e-7
    negatives=[]
    for name,fn in [('partial target in complete mode',lambda:fit(p,f,t2,g2,**{**opts,'mode':'complete'})),
        ('missing observation',lambda:fit(p,f,t+[0,0,1],g,**s)),('reversed normals',lambda:fit(p,f,t,g[:,::-1],**s)),
        ('movement budget',lambda:fit(p,f,t,g,**{**s,'max_move_m':.0005})),
        ('part mismatch',lambda:fit(p,f,t,g,**{**s,'source_parts':np.zeros(len(f),int),'target_parts':np.ones(len(g),int)}))]:
        try:fn()
        except ValueError as exc:negatives.append(dict(test=name,reason=str(exc)))
        else:raise AssertionError(name)
    return dict(complete=r,partial=partial,parts=parts,landmark=handles,negative_controls=negatives)
if __name__=='__main__':print(json.dumps(run(),indent=2,allow_nan=False))

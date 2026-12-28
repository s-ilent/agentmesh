import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np,trimesh
from scipy.spatial import ConvexHull
from agentmesh.bevel_recovery import recover
from agentmesh.cylindrical_registration import transfer
def run():
    # Chamfered cube: vertices are permutations of (.05,.05,.045).
    import itertools
    v=np.unique([np.asarray(s)*q for q in set(itertools.permutations([.05,.05,.045])) for s in itertools.product((-1,1),repeat=3)],axis=0)
    h=ConvexHull(v);f=h.simplices.copy()
    for i,t in enumerate(f):
        a,b,c=v[t]
        if np.cross(b-a,c-a)@h.equations[i,:3]<0:f[i]=t[::-1]
    ids=np.flatnonzero(np.max(abs(h.equations[:,:3]),axis=1)>.99999)
    parent,r=recover(v,f,ids,max_expansion_m=.005)
    assert np.allclose(np.ptp(parent["vertices"],axis=0),.1)
    assert r["support_planes"]==6 and r["parent_triangles"]==12
    def patch(n,m):
        p=np.array([[.3*np.cos(t),.3*np.sin(t),z] for z in np.linspace(0,.2,m+1) for t in np.linspace(-.6,.6,n+1)])
        f=[]
        for j in range(m):
            for i in range(n):
                k=j*(n+1)+i;f.extend([[k,k+1,k+n+2],[k,k+n+2,k+n+1]])
        return p,np.asarray(f)
    sp,sf=patch(4,2);tp,tf=patch(3,2)
    theta=np.arctan2(sp[:,1],sp[:,0]);labels=(theta[sf].mean(1)>0).astype(int)
    uv=np.column_stack([theta,sp[:,2]])[sf];uv[labels==1]+=2.
    frame=dict(origin=[0,0,0],axis=[0,0,1],radial=[1,0,0])
    out,rep=transfer(sp,sf,labels,uv,tp,tf,max_distance_m=.01,**frame)
    assert rep["output_triangles"]>len(tf) and len(set(out["chart"]))==2
    expected=out["parameter_uv"][out["faces"]]+2*out["chart"][:,None,None]
    assert np.max(abs(out["corner_values"]-expected))<1e-9
    grid_checks=[]
    for n,m in [(3,1),(3,2),(5,2),(5,3),(7,1),(7,2),(7,3)]:
        q,g=patch(n,m)
        result,report=transfer(sp,sf,labels,uv,q,g,max_distance_m=.01,**frame)
        grid_checks.append(dict(columns=n,rows=m,triangles=report["output_triangles"],distance_m=report["max_registered_distance_m"]))
    negatives=[]
    for name,fn in [
        ("expansion",lambda:recover(v,f,ids,max_expansion_m=.0001)),
        ("unbounded",lambda:recover(v,f,ids[:4])),
        ("distance",lambda:transfer(sp,sf,labels,uv,tp*np.array([1.1,1.1,1]),tf,max_distance_m=.0001,**frame)),
        ("reversed",lambda:transfer(sp,sf[:,::-1],labels,uv,tp,tf,max_distance_m=.01,**frame))]:
        try:fn()
        except ValueError as e:negatives.append(dict(test=name,reason=str(e)))
        else:raise AssertionError(name)
    return dict(parent=r,registration=rep,grid_checks=grid_checks,negative_controls=negatives)
if __name__=="__main__":print(json.dumps(run(),indent=2))

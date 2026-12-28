import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np
from agentmesh.patch_network import join,sample,shell
from agentmesh.surface_deform import brush,arap,distances

def grid(n=9):
    p=np.array([[i*.01,j*.01,0.] for j in range(n) for i in range(n)])
    f=np.array([tri for j in range(n-1) for i in range(n-1) for k in [j*n+i] for tri in [[k,k+1,k+n+1],[k,k+n+1,k+n]]])
    return p,f

def run():
    spec=json.loads((Path(__file__).resolve().parents[1]/"examples/stitched-panel.json").read_text())
    nets=np.asarray(spec["parts"][0]["shape"]["nets"])*.001
    joined,r=join(nets,max_edit_m=.01)
    p,f,n,uv,s=sample(joined,u_segments=12,v_segments=12)
    v,g,h=shell(joined,.003,u_segments=12,v_segments=12)
    assert s["welded_seam_vertices"]==13 and s["max_seam_normal_angle_deg"]<1e-4
    assert np.allclose(np.linalg.norm(v[len(p):]-v[:len(p)],axis=1),.003,atol=1e-12)
    assert r["after"][0]["derivative_delta_m"]<1e-12
    p,f=grid();q=np.r_[p,p+[0,0,.001]];g=np.r_[f,f+len(p)]
    out,br=brush(q,g,[dict(seed=40,radius_m=.035,amount_m=.004)],pins=[0],max_move_m=.005)
    assert np.array_equal(out[len(p):],q[len(p):]) and np.array_equal(out[0],q[0])
    assert br["moved_vertices"]>0
    # Block every graph edge incident to the seed.
    incident={tuple(sorted((int(a),int(b)))) for t in f for a,b in zip(t,np.roll(t,-1)) if 40 in (a,b)}
    d=distances(p,f,[40],barriers=sorted(incident))
    assert np.count_nonzero(np.isfinite(d))==1
    angle=np.deg2rad(35);R=np.array([[np.cos(angle),0,np.sin(angle)],[0,1,0],[-np.sin(angle),0,np.cos(angle)]])
    target=p@R.T+[.01,.02,.03]
    ar,rr=arap(p,f,{i:target[i] for i in [0,8,72,80]},iterations=100,max_edge_strain=.1)
    error=float(np.linalg.norm(ar-target,axis=1).max())
    assert error<.001 and rr["max_constraint_error_m"]==0 and rr["max_edge_strain"]<.001
    bend={i:p[i]+[0,0,.015] for i in range(72,81)}
    ar2,rr2=arap(p,f,bend,pins=list(range(9)),iterations=60,max_edge_strain=.2)
    assert np.array_equal(ar2[:9],p[:9]) and rr2["final_energy"]<rr2["initial_energy"]
    bad=[]
    for name,fn in [("seam correction",lambda:join(nets,max_edit_m=.0001)),("unjoined seam",lambda:sample(nets)),("unconstrained component",lambda:arap(q,g,{0:q[0]})),("motion limit",lambda:brush(p,f,[dict(seed=40,radius_m=.035,amount_m=.004)],max_move_m=.001)),("invalid barrier",lambda:distances(p,f,[40],barriers=[(0,80)]))]:
        try:fn()
        except ValueError as e:bad.append(dict(test=name,reason=str(e)))
        else:raise AssertionError(name)
    return dict(join=r,shell=h,brush=br,disconnected_sheet_unchanged=True,barrier_isolated_seed=True,rigid=rr,rigid_max_error_m=error,bend=rr2,negative_controls=bad)
if __name__=="__main__":print(json.dumps(run(),indent=2))

import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np
from agentmesh.surfacing import profile_loft,coons_patch,patch_shell,sculpt_displacement
from agentmesh.curves import bezier
def run():
    spec=json.loads((Path(__file__).resolve().parents[1]/"examples/smooth-surface-study.json").read_text())
    shape=spec["parts"][0]["shape"];s=np.asarray(shape["sections"],float);s[:,:5]*=.001
    p,f,r=profile_loft(s,segments=48,steps_per_span=8)
    rings=p.reshape(-1,48,3)
    for j,i in enumerate(r["control_ring_indices"]):
        z,cx,cy,rx,ry,e,a=s[j];a=np.deg2rad(a)
        assert np.allclose(rings[i,0],[cx+rx*np.cos(a),cy+rx*np.sin(a),z],atol=1e-12)
    assert np.all(np.diff(rings[:,0,2])>0)
    rails={k:np.asarray(v)*.001 for k,v in spec["parts"][1]["shape"]["rails"].items()}
    q,g,n,uv=coons_patch(rails,u_segments=24,v_segments=16)
    grid=q.reshape(17,25,3)
    errors=[np.max(abs(grid[0]-bezier(rails["bottom"],25))),np.max(abs(grid[-1]-bezier(rails["top"],25))),
            np.max(abs(grid[:,0]-bezier(rails["left"],17))),np.max(abs(grid[:,-1]-bezier(rails["right"],17)))]
    assert max(errors)<1e-12
    v,t,shell=patch_shell(rails,.004,u_segments=24,v_segments=16)
    assert np.allclose(np.linalg.norm(v[:len(q)]-v[len(q):],axis=1),.004,atol=1e-12)
    # Normal sculpt on a tessellated patch, pin the entire boundary.
    tris=np.array([x for a,b,c,d in g for x in ([a,b,c],[a,c,d])])
    pins=np.flatnonzero(np.any((uv==0)|(uv==1),axis=1)).tolist()
    out,sculpt=sculpt_displacement(q,tris,[dict(center_m=q[len(q)//2].tolist(),radius_m=.035,amount_m=.004)],pins=pins,max_move_m=.005)
    assert np.array_equal(out[pins],q[pins]) and sculpt["moved_vertices"]>0
    negatives=[]
    for name,fn in [("invalid loft order",lambda:profile_loft(s[::-1])),
        ("broken rails",lambda:coons_patch({**rails,"top":rails["top"]+.001})),
        ("sculpt budget",lambda:sculpt_displacement(q,tris,[dict(center_m=q[len(q)//2].tolist(),radius_m=.035,amount_m=.004)],max_move_m=.001))]:
        try:fn()
        except ValueError as e:negatives.append(dict(test=name,reason=str(e)))
        else:raise AssertionError(name)
    return dict(loft=r,rail_max_error_m=float(max(errors)),shell=shell,sculpt=sculpt,negative_controls=negatives)
if __name__=="__main__":print(json.dumps(run(),indent=2))

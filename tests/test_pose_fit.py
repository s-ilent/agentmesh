import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np
from agentmesh.pose_fit import fit,skin,audit_clearance

def tube(z,r,N=12,closed=False):
    p=np.array([[rad*np.cos(a),rad*np.sin(a),h] for h,rad in zip(z,r) for a in np.arange(N)*2*np.pi/N]);f=[]
    for j in range(len(z)-1):
        for i in range(N):
            a=j*N+i;b=j*N+(i+1)%N;c=b+N;d=a+N;f.extend([[a,b,c],[a,c,d]])
    if closed:
        for i in range(1,N-1):f.extend([[0,i+1,i],[(len(z)-1)*N,(len(z)-1)*N+i,(len(z)-1)*N+i+1]])
    return p,np.array(f)

def fixture(angles=(0,35,-35,55)):
    z=np.linspace(-.12,.12,9);bp,bf=tube(z,np.full(9,.04),closed=True)
    p,f=tube(z[1:-1],np.array([.045,.042,.041,.041,.041,.042,.045]))
    w=lambda v,shift:np.clip((v[:,2]+.045+shift)/.09,0,1)
    b=w(bp,0);bw=np.column_stack([1-b,b]);g=w(p,.008);gw=np.column_stack([1-g,g]);poses=[]
    for angle in angles:
        a=np.deg2rad(angle);m=np.repeat(np.eye(4)[None],2,axis=0);m[1,:3,:3]=[[np.cos(a),0,np.sin(a)],[0,1,0],[-np.sin(a),0,np.cos(a)]]
        poses.append(dict(name=str(angle),matrices=m.tolist(),body_vertices=skin(bp,bw,m).tolist(),body_faces=bf.tolist()))
    return p,f,gw,poses,list(range(12))+list(range(len(p)-12,len(p)))

def run():
    p,f,w,poses,pins=fixture();q,r=fit(p,f,w,poses,pins=pins,clearance_m=.002,max_move_m=.012,max_edge_strain=.25,iterations=20)
    assert np.array_equal(p[pins],q[pins]);assert any(x['penetrating_samples'] for x in r['before']);assert all(x['below_clearance_samples']==0 for x in r['after'])
    _,_,_,heldout,_=fixture((20,-20,45))
    audit=audit_clearance(q,f,w,heldout)
    assert audit["passes"],audit
    bad=[]
    for name,fn in [('all pinned',lambda:fit(p,f,w,poses,pins=list(range(len(p))),iterations=2)),('unnormalized',lambda:skin(p,w*.5,poses[0]['matrices'])),('open collider',lambda:fit(p,f,w,[{**poses[0],'body_faces':poses[0]['body_faces'][:-1]}]))]:
        try:fn()
        except ValueError as ex:bad.append({'test':name,'reason':str(ex)})
        else:raise AssertionError(name)
    return dict(fit=r,heldout=audit,negative_controls=bad)
if __name__=='__main__':print(json.dumps(run(),indent=2))

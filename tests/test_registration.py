"""Known rigid pose, ambiguity, exact surface queries and registration gates."""
import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np,trimesh
from scipy.spatial.transform import Rotation
from agentmesh.registration import register,Surface,apply,landmark_pose,correspondence

def fixture():
    p=np.array([[0,0,0],[.13,0,0],[.13,.08,0],[0,.08,0],[0,0,.04],[.13,0,.055],[.10,.08,.075],[0,.08,.04],[.04,.035,.10]])
    m=trimesh.convex.convex_hull(p);p,f=m.vertices,m.faces
    q,g=trimesh.remesh.subdivide(p,f)
    R=Rotation.from_euler("xyz",[37,-28,112],degrees=True).as_matrix();t=np.array([.21,-.13,.08])
    return p,f,apply(q,R,t),g,R,t

def run():
    p,f,q,g,R,t=fixture()
    m,r=register(p,f,q,g,max_distance_m=.001,samples=192,iterations=15,candidates=4)
    assert np.max(abs(m[:3,:3]-R))<1e-8 and np.max(abs(m[:3,3]-t))<1e-8
    # Perturbed initial pose, independently tessellated target with noise.
    rng=np.random.default_rng(33)
    noisy=q+rng.normal(0,.00008,q.shape)
    init=m.copy();init[:3,:3]=Rotation.from_euler("xyz",[3,-2,4],degrees=True).as_matrix()@R
    init[:3,3]+=[.002,-.001,.001]
    refined,rr=register(p,f,noisy,g,max_distance_m=.001,samples=256,iterations=60,initial=init)
    rotation_error=float(np.degrees(Rotation.from_matrix(refined[:3,:3]@R.T).magnitude()))
    translation_error=float(np.linalg.norm(refined[:3,3]-t))
    assert rotation_error<.5 and translation_error<.0005
    # Exact nearest queries vs brute-force over every triangle.
    targets=rng.uniform(-.05,.15,(40,3))
    surface=Surface(p,f);cp,d,ids=surface.nearest(targets)
    _,brute,_=trimesh.proximity.closest_point_naive(trimesh.Trimesh(vertices=p,faces=f,process=False),targets)
    assert np.max(abs(d-brute))<1e-12
    points=p[f].mean(1)
    corr=correspondence(p,f,points,max_distance_m=1e-8)
    weights=corr["barycentric"]
    values=p@np.array([2.,-1.,.5])+1
    transferred=np.einsum("ni,ni->n",weights,values[f[corr["triangle"]]])
    assert np.allclose(transferred,points@np.array([2.,-1.,.5])+1,atol=1e-12)
    lm,lmr=landmark_pose(p,apply(p,R,t))
    assert np.allclose(lm,m,atol=1e-8)
    bad=[]
    def reject(name,fn,contains=None):
        try:fn()
        except ValueError as e:
            if contains is not None:assert contains in str(e),(name,str(e))
            bad.append(dict(test=name,reason=str(e)))
        else:raise AssertionError(name)
    box=trimesh.creation.box(extents=[.1,.07,.04])
    reject("symmetry",lambda:register(box.vertices,box.faces,apply(box.vertices,R,t),box.faces,max_distance_m=.001,samples=128,iterations=8,candidates=6),"Ambiguous")
    reject("scale mismatch",lambda:register(p,f,q*1.3,g,max_distance_m=.001,samples=128,iterations=10,candidates=4),"coverage")
    reflection=m.copy();reflection[:3,0]*=-1
    reject("reflected initial pose",lambda:register(p,f,q,g,max_distance_m=.001,samples=64,initial=reflection),"proper")
    reject("distant transfer",lambda:correspondence(p,f,[[1,1,1]],max_distance_m=.001))
    return dict(exact=r,pose_rotation_error_max=float(abs(m[:3,:3]-R).max()),pose_translation_error_m=float(np.linalg.norm(m[:3,3]-t)),
                noisy=rr,noisy_rotation_error_deg=rotation_error,noisy_translation_error_m=translation_error,
                nearest_bruteforce_max_error_m=float(abs(d-brute).max()),linear_attribute_error=float(abs(transferred-(points@np.array([2.,-1.,.5])+1)).max()),
                landmark=lmr,negative_controls=bad)

if __name__=="__main__":print(json.dumps(run(),indent=2))

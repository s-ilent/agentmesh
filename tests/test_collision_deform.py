"""Host numerical tests for collision and constrained mesh editing."""

# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import json
import numpy as np
from agentmesh.collision import prism_decompose
from agentmesh.profiles import polygon
from agentmesh.deform import harmonic
import trimesh

def run():
    region=polygon([(0,0),(1,0),(1,.8),(.7,.8),(.7,1),(0,1)], [[(.2,.2),(.2,.4),(.4,.4),(.4,.2)]])
    d=prism_decompose(region,.08)
    assert d["initial_triangles"]==10 and d["piece_count"]==4
    assert d["union_error_m2"]<1e-14 and d["overlap_area_m2"]<1e-14
    assert abs(d["original_volume_m3"]-.072)<1e-12
    for p in d["pieces"]:
        mesh=trimesh.Trimesh(vertices=p["vertices"],faces=p["faces"],process=False)
        assert mesh.is_convex and mesh.is_watertight and mesh.is_winding_consistent
    repeat=prism_decompose(region,.08)
    assert repeat==d
    q=np.array([[x/10,y/10,0] for y in range(6) for x in range(6)])
    f=[]
    for y in range(5):
        for x in range(5):
            i=y*6+x;f.extend([[i,i+1,i+7],[i,i+7,i+6]])
    f=np.asarray(f)
    p,r=harmonic(q,f,{i:[0,0,.04] for i in range(30,36)},pins=list(range(6)),max_displacement_m=.05)
    assert np.array_equal(p[:6],q[:6]) and np.allclose(p[30:,2],.04)
    assert np.all(p[:,2]>=-1e-12) and np.all(p[:,2]<=.04+1e-12)
    assert np.array_equal(p[:,:2],q[:,:2]) and r["free_residual"]<1e-12
    negatives=[]
    for name,fn in [
        ("unconstrained component",lambda:harmonic(np.r_[q,[[2,2,0],[3,2,0],[2,3,0]]],np.r_[f,[[36,37,38]]],{0:[0,0,.01]})),
        ("conflicting handle",lambda:harmonic(q,f,{0:[0,0,.01]},pins=[0])),
        ("displacement budget",lambda:harmonic(q,f,{0:[0,0,.1]},pins=[1],max_displacement_m=.05)),
        ("invalid collision piece cap",lambda:prism_decompose(region,.08,max_vertices=2))
    ]:
        try:fn()
        except ValueError as e:negatives.append({"test":name,"error":str(e)})
        else:raise AssertionError(name)
    pieces=d.pop("pieces")
    return dict(decomposition=d,piece_triangles=[p["triangle_count"] for p in pieces],
        piece_volumes_m3=[p["volume_m3"] for p in pieces],deterministic=True,deformation=r,negative_controls=negatives)

if __name__=="__main__":print(json.dumps(run(),indent=2,allow_nan=False))

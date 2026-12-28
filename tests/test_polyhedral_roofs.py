"""Host qualification for non-axis-aligned collision and concave orthogonal roofs."""

# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import json
import numpy as np
import trimesh
from agentmesh.polyhedral_collision import decompose
from agentmesh.orthogonal_roofs import build
from test_orthogonal_collision import voxel_surface

def compact(r):return {k:v for k,v in r.items() if k not in ("vertices","faces","pieces")}
def run():
    cells={(i,j,k) for i in range(3) for j in range(3) for k in range(2)
           if k==0 and (i,j)!=(1,1) or k==1 and i==0}
    p,f=voxel_surface(cells)
    a=np.array([[1,.22,.08],[.16,1,.2],[.04,.1,1]])
    p=p@a
    r=decompose(p,f);raw=decompose(p,f,merge=False)
    assert r["piece_count"]==5 and raw["piece_count"]==11
    assert abs(r["piece_volume_m3"]-len(cells)*.001*np.linalg.det(a))<1e-12
    assert r["boundary_difference_m2"]<1e-12
    assert decompose(p,f)==r
    roof_inputs=[
       ("L",[(0,0),(2,0),(2,1),(1,1),(1,2),(0,2)],[],.5),
       ("courtyard",[(0,0),(4,0),(4,3),(0,3)], [[(1,1),(1,2),(2,2),(2,1)]],1.),
       ("T",[(0,0),(1,0),(1,1),(2,1),(2,2),(-1,2),(-1,1),(0,1)],[],.5)]
    roofs={};sloped=None
    for name,outline,holes,rise in roof_inputs:
        rr=build(outline,holes=holes,pitch_deg=30)
        assert abs(rr["ridge_height_m"]-rise*np.tan(np.pi/6))<1e-8
        assert rr["max_section_error_m2"]<1e-10
        assert rr["footprint_error_m2"]<1e-9
        assert build(outline,holes=holes,pitch_deg=30)==rr
        m=trimesh.Trimesh(vertices=rr["vertices"],faces=rr["faces"],process=False)
        assert m.is_watertight and m.is_winding_consistent and m.volume>0
        roofs[name]=compact(rr)
        if name=="L":sloped=decompose(rr["vertices"],rr["faces"])
    assert sloped["piece_count"]==2 and sloped["boundary_difference_m2"]<1e-12
    negatives=[]
    for name,fn in [
        ("plane budget",lambda:decompose(p,f,max_planes=2)),
        ("cell budget",lambda:decompose(p,f,max_cells=1)),
        ("hull budget",lambda:decompose(p,f,max_hulls=1)),
        ("open input",lambda:decompose(p,f[:-1])),
        ("nonorthogonal roof",lambda:build([(0,0),(1,0),(.5,1)])),
        ("roof line budget",lambda:build(roof_inputs[0][1],max_lines=1)),
        ("invalid hole",lambda:build(roof_inputs[1][1],holes=[[(5,5),(6,5),(6,6),(5,6)]]))
    ]:
        try:fn()
        except ValueError as e:negatives.append(dict(test=name,reason=str(e)))
        else:raise AssertionError(name)
    return dict(skewed_collision=compact(r),unmerged=compact(raw),sloped_collision=compact(sloped),
        roofs=roofs,deterministic=True,negative_controls=negatives)
if __name__=="__main__":print(json.dumps(run(),indent=2,allow_nan=False))


# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import numpy as np,json
from agentmesh.orthogonal_collision import decompose

def voxel_surface(cells,scale=.1):
    cells=set(cells);verts=[];faces=[];idx={}
    def v(p):
        t=tuple(p)
        if t not in idx:idx[t]=len(verts);verts.append([x*scale for x in t])
        return idx[t]
    for cell in sorted(cells):
        for axis in range(3):
            a,b=[x for x in range(3) if x!=axis]
            for sign in (-1,1):
                near=list(cell);near[axis]+=sign
                if tuple(near) in cells:continue
                face=[]
                for u,w in [(0,0),(1,0),(1,1),(0,1)]:
                    q=list(cell);q[axis]+=int(sign>0);q[a]+=u;q[b]+=w;face.append(v(q))
                if sign*(1 if axis!=1 else -1)<0:face=face[::-1]
                faces.extend([face[:3],[face[0],face[2],face[3]]])
    return np.asarray(verts),np.asarray(faces)

def run():
    cells={(i,j,k) for i in range(3) for j in range(3) for k in range(2)
           if k==0 and (i,j)!=(1,1) or k==1 and i==0}
    p,f=voxel_surface(cells)
    r=decompose(p,f)
    assert r["occupied_cells"]==len(cells) and r["boundary_difference_m2"]<1e-12
    assert abs(r["box_volume_m3"]-len(cells)*.001)<1e-12
    assert decompose(p,f)==r
    neg=[]
    for name,fn in [("grid budget",lambda:decompose(p,f,max_cells=1)),
                    ("nonorthogonal",lambda:decompose(p@np.array([[1,.3,0],[0,1,0],[0,0,1]]),f))]:
        try:fn()
        except ValueError as e:neg.append({"test":name,"reason":str(e)})
        else:raise AssertionError(name)
    return dict(result=r,negative_controls=neg)
if __name__=="__main__":print(json.dumps(run(),indent=2))

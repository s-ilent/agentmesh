
# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import numpy as np
from agentmesh.assembly import assembled_positions
from agentmesh.locality import descriptors

def controls():
    ids=np.array([1,2],np.int32);verts=np.arange(6,dtype=np.int32).reshape(2,3)
    p=np.array([[0,0,0],[1,0,0],[0,1,0],[8,0,0],[9,0,0],[8,1,0]],float)
    d=np.array([[0,0,0]]*3+[[-7,0,0]]*3,float)
    assembled=assembled_positions(p,verts,d)
    assert np.ptp(assembled,axis=0).tolist()==[2.,1.,0.]
    bad=d.copy();bad[4,0]+=1
    try:assembled_positions(p,verts,bad)
    except ValueError:pass
    else:raise AssertionError("Nonrigid mapping accepted")
    l=np.zeros((6,13),np.int32);l[:6,:6]=1;l[:6,7:]=2
    im=np.zeros((6,13,1),np.uint8)
    # 16 white texels each: interior-only vs boundary-only.
    im[1:5,1:5]=255
    coords=np.argwhere(l==2)
    edge=[(y,x) for y,x in coords if y in (0,5) or x in (7,12)]
    for y,x in edge[:16]:im[y,x]=255
    c={"roughness":im};sem={"roughness":"linear"}
    no=descriptors(ids,verts,p,l,c,sem,edge_weight=0)
    yes=descriptors(ids,verts,p,l,c,sem,edge_weight=1)
    dist0=float(np.linalg.norm(no[1][1]-no[2][1]))
    dist1=float(np.linalg.norm(yes[1][1]-yes[2][1]))
    assert dist0<1e-12 and dist1>.1
    return {"nonrigid_rejected":True,"histogram_only_distance":dist0,"boundary_distance":dist1}

if __name__=="__main__":print(controls())

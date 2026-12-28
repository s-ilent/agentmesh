
# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import json
import numpy as np
from agentmesh.density_pack import pack
from agentmesh.uv_backends import chart_ids
from agentmesh.chart_condition import inspect
from agentmesh.packing_proxy import outline_proxy

def run():
    p=np.array([[0,0,0],[.1,0,0],[.1,.1,0],[0,.1,0],[.05,1e-8,0]],float)
    f=np.array([[0,1,4],[1,2,4],[2,3,4],[3,0,4]],np.int32)
    u=np.array([[.1,.1],[.5,.1],[.5,.5],[.1,.5],[.3,.105]],float)
    uv=u[f];ids=chart_ids(f,uv)
    diag=inspect(p,f,uv,ids);assert diag[0]["thin_faces"]==[0]
    try:pack(p,f,uv,ids,{1:1.},size=512,padding=4)
    except ValueError as e:
        assert "Chart partition changed" in str(e);failure=str(e)
    else:raise AssertionError("Expected upstream exclusion")
    ring=np.array([[.58,.1],[.88,.1],[.88,.4],[.58,.4],[.65,.17],[.81,.17],[.81,.33],[.65,.33]])
    rf=np.array([[j,(j+1)%4,(j+1)%4+4] for j in range(4)]+[[j,(j+1)%4+4,j+4] for j in range(4)],np.int32)
    pp=np.vstack([p,np.c_[ring,np.zeros(len(ring))]]);ff=np.vstack([f,rf+len(p)])
    uu=np.concatenate([uv,ring[rf]]);ii=chart_ids(ff,uu)
    kw=dict(size=512,padding=4,min_density={1:2000.,2:380.},outline_proxies=True)
    qq,jj,r=pack(pp,ff,uu,ii,{1:1.,2:.75},**kw)
    q2,j2,r2=pack(pp,ff,uu,ii,{1:1.,2:.75},**kw)
    assert np.array_equal(qq,q2) and np.array_equal(jj,j2) and r==r2
    assert r["proxy_report"][1]["proxy_triangles"]==2 and r["proxy_report"][2]["holes"]==1
    neg=[]
    try:pack(pp,ff,uu,ii,{1:1.,2:.75},size=512,padding=4,min_density={2:500.},outline_proxies=True)
    except ValueError as e:
        assert "Protected density lost" in str(e);neg.append(str(e))
    else:raise AssertionError("Density failure accepted")
    try:outline_proxy(np.stack([uv[1],uv[1]]))
    except ValueError as e:neg.append(str(e))
    else:raise AssertionError("Overlapping proxy accepted")
    return dict(physical_cutoff=diag,original_failure=failure,proxy_result=r,deterministic=True,negative_controls=neg)
if __name__=="__main__":print(json.dumps(run(),indent=2,allow_nan=False))

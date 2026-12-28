"""Declared support is a conservative shape contract, not a new texture mask."""

# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import numpy as np
from agentmesh.surface_stamps import Stamp,apply_stamps,disk_support
from test_surface_stamps import quad

def run():
    p,i,uv,n,t,maps=quad()
    c=(.014,.006,0.);u=(1.,0.,0.);v=(0.,1.,0.)
    r=.003
    def disk(xy):
        return {"alpha":(np.linalg.norm(xy,axis=1)<r).astype(float),"albedo":[.05,.05,.05]}
    plain=Stamp("rect",c,u,v,(r,r),(0,1),disk)
    shaped=Stamp("disk",c,u,v,(r,r),(0,1),disk,support_polygons=disk_support(r))
    # An occluder in a transparent corner of the bounding rectangle is
    # unrelated to actual disk support.
    blocker=np.array([[[.0167,.0087,.001],[.0169,.0087,.001],[.0169,.0089,.001]]])
    try:apply_stamps(p,i,uv,n,t,maps,[plain],blockers=blocker)
    except ValueError as e:assert "blocked" in str(e)
    else:raise AssertionError("Rectangular footprint ignored blocker")
    a,_=apply_stamps(p,i,uv,n,t,maps,[shaped],blockers=blocker)
    b,_=apply_stamps(p,i,uv,n,t,maps,[plain])
    assert all(np.array_equal(a[k],b[k]) for k in a)
    smaller=Stamp("bad",c,u,v,(r,r),(0,1),disk,support_polygons=disk_support(r/2))
    try:apply_stamps(p,i,uv,n,t,maps,[smaller])
    except ValueError as e:assert "Evaluator exceeds" in str(e)
    else:raise AssertionError("Underdeclared support accepted")
    actual=np.array([[[.014,.006,.001],[.0145,.006,.001],[.014,.0065,.001]]])
    try:apply_stamps(p,i,uv,n,t,maps,[shaped],blockers=actual)
    except ValueError as e:assert "blocked" in str(e)
    else:raise AssertionError("Real blocker accepted")
    return {"transparent_corner_ignored":True,"raster_equal":True,"underdeclared_support_rejected":True,"actual_blocker_rejected":True}
if __name__=="__main__":print(run())

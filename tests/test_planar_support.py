
# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import numpy as np
from agentmesh.planar_support import inspect_support
def run():
    # A circular feature fits in a narrow strip; the larger allocation does not.
    p=np.array([[-.01,-.003,0],[.01,-.003,0],[.01,.003,0],[-.01,.003,0]])
    t=p[[[0,1,2],[0,2,3]]]
    r=inspect_support(t,(0,0,0),(1,0,0),(0,1,0),(.004,.004),
                      support_radius_m=.0029,angles_deg=range(90))
    assert r["disc_support_fits"] and not r["rectangle"]["fits"]
    assert abs(r["center_clearance_m"]-.003)<1e-12
    s=inspect_support(t,(0,0,0),(1,0,0),(0,1,0),(.002,.008),
                      angles_deg=(0,90))
    assert s["rectangle"]["fits"] and s["rectangle"]["angle_deg"]==90
    try:inspect_support(t[:,::-1],(0,0,0),(1,0,0),(0,1,0),(.002,.002))
    except ValueError:pass
    else:raise AssertionError("Back-facing receiver accepted")
    return "pass"
if __name__=="__main__":print(run())

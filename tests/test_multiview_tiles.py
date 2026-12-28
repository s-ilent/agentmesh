"""Host tests for reference calibration and conforming relief tiles."""

# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import json
from pathlib import Path
import numpy as np
from agentmesh.multiview import solve,project,triangulate,fit_pose
from agentmesh.surface_tiles import generate

def run():
    examples=_ROOT/"examples"
    spec=json.loads((examples/"multiview-reference.json").read_text())
    r=solve(spec)
    assert all(v["independent_validation"] for v in r["calibration"].values())
    assert all(v["max_px"]<.5 for v in r["calibration"].values())
    assert max(max(v["holdout"].values()) for v in r["calibration"].values())<.5
    assert abs(r["measurements"]["span"]["error_m"])<.0001
    assert abs(r["cameras"]["right"]["K"][0][0]-1050)<5
    actual={"A":[-.06,-.12,.08],"B":[.08,-.12,.08]}
    errors={k:float(np.linalg.norm(np.asarray(v)-actual[k])) for k,v in r["reconstructed_m"].items()}
    assert max(errors.values())<.0005
    p=np.array([[0,0,0],[1,0,0],[1,.8,0],[0,.8,0]])
    f=np.array([[0,1,2],[0,2,3]])
    motif=dict(outer=[[0,0],[1,0],[1,1],[0,1]],holes=[[[.3,.3],[.3,.7],[.7,.7],[.7,.3]]])
    planar,a=generate(p,f,p[:,:2],pitch_uv=(.25,.2),gap_uv=(.02,.02),motif=motif,height_m=.01)
    assert len(planar)==16 and abs(a["volume_m3"]-16*.23*.18*.84*.01)<1e-12
    assert abs(a["uv_area_error"])<1e-12
    s=json.loads((examples/"curved-relief.json").read_text())
    curved,b=generate(s["vertices_m"],s["faces"],s["uv"],**s["pattern"])
    assert len(curved)==25 and b["uv_area_error"]<1e-12
    assert generate(s["vertices_m"],s["faces"],s["uv"],**s["pattern"])[0]==curved
    _,full=generate(s["vertices_m"],s["faces"],s["uv"],**{**s["pattern"],"boundary":"full"})
    assert full["tiles"]<b["tiles"]
    bad=[]
    def reject(name,fn):
        try:fn()
        except ValueError as e:bad.append(dict(test=name,reason=str(e)))
        else:raise AssertionError(name)
    cam=r["cameras"]["left"];x=actual["A"];y=project(cam,[x])[0]
    reject("zero stereo baseline",lambda:triangulate([cam,cam],[y,y]))
    reject("coplanar camera landmarks",lambda:fit_pose([[i%3,i//3,0] for i in range(6)],[[i%3+2,i//3+2] for i in range(6)],cam["K"]))
    corrupt=json.loads(json.dumps(spec));corrupt["views"]["left"]["holdout_px"]["P8"][0]+=20
    reject("independent holdout failure",lambda:solve(corrupt))
    reject("overlapping carrier UV",lambda:generate(p,np.r_[f,f],p[:,:2]))
    reject("tile budget",lambda:generate(p,f,p[:,:2],max_tiles=1))
    reject("reversed carrier UV",lambda:generate(p,f,p[:,[1,0]]))
    return dict(multiview=r,reconstruction_error_m=errors,planar_tiles=a,curved_tiles=b,full_only=full,deterministic_tiles=True,negative_controls=bad)
if __name__=="__main__":print(json.dumps(run(),indent=2,allow_nan=False))

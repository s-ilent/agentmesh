
# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import json,tempfile,sys
from pathlib import Path
import numpy as np
from shapely.geometry import box
import trimesh
from agentmesh.cad import export
from agentmesh.profiles import polygon,offset,extrude
from agentmesh.spatial import snap,choose_pose,convex_proxy
def run():
    examples=_ROOT/"examples"
    cad={}
    with tempfile.TemporaryDirectory() as tmp:
        for name in ("cad-mount","cad-loft","cad-sweep"):
            cad[name]=export(json.loads((examples/(name+".json")).read_text()),Path(tmp)/name)
            assert cad[name]["high"]["triangle_count"]>cad[name]["low"]["triangle_count"]
    s=json.loads((examples/"profile-aperture.json").read_text())
    region=polygon(s["outer_m"],s["holes_m"])
    pr=extrude(region,s["depth_m"])
    assert abs(pr["volume_m3"]-.072)<1e-10
    assert offset(region,.02).area>region.area>offset(region,-.02).area
    source=np.eye(4);source[:3,3]=[.1,0,.02]
    target=np.eye(4);target[:3,3]=[1.2,.5,.8]
    assert np.allclose(snap(source,target)@source,target)
    placement=choose_pose(box(-.2,-.2,.2,.2),(0,.5),box(0,0,3,3),
        [{"footprint":box(1,1,2,2),"z_interval":(0,1)}],
        [{"xy":[1.5,1.5]},{"xy":[.1,.1]},{"xy":[.5,.5]}],margin=.05)
    assert placement["selected"]=={"xy":[.5,.5]}
    cube=trimesh.creation.box(extents=[.1,.2,.3]);cube.apply_transform(trimesh.transformations.rotation_matrix(.31,[0,0,1]))
    proxy=convex_proxy(cube.vertices)
    assert np.allclose(sorted(proxy["obb_extents_m"]),[.1,.2,.3])
    return dict(cad=cad,profile={k:v for k,v in pr.items() if k not in ("vertices","faces")},
        offsets_m2=[offset(region,-.02).area,region.area,offset(region,.02).area],
        socket_transform_pass=True,placement=placement,convex_proxy=proxy)
if __name__=="__main__":print(json.dumps(run(),indent=2,allow_nan=False))

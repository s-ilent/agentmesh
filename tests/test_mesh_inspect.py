
# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bpy,numpy as np
from agentmesh import primitives,mesh_inspect as mi
bpy.ops.wm.read_factory_settings(use_empty=True)
o=primitives.box("plate",(.12,.08,.01))
p,f=mi.evaluated(o);th=mi.thickness(p,f)
assert th["hit_count"]==12 and abs(th["min_sampled_m"]-.01)<1e-7
curvature=mi.angle_defect(p,f);assert np.allclose(curvature,np.pi/2)
assert abs(curvature.sum()-4*np.pi)<1e-10
other=primitives.box("other",(.02,.02,.02));other.location=(.055,0,0)
bpy.context.view_layer.update();q,g=mi.evaluated(other)
cross=mi.overlaps(p,f,q,g);assert cross["pair_count"]>0
other.location=(.3,0,0);bpy.context.view_layer.update();q,g=mi.evaluated(other)
assert mi.overlaps(p,f,q,g)["pair_count"]==0
# Known scalar field on a planar triangle.
p0=np.array([[0,0,0],[1,0,0],[0,1,0]],float)
v,r=mi.transfer(p0,[[0,1,2]],[0.,1.,2.],[[.25,.25,.001]],max_distance_m=.002)
assert abs(v[0]-.75)<1e-6
try:mi.transfer(p0,[[0,1,2]],[0.,1.,2.],[[.25,.25,1.]],max_distance_m=.002)
except ValueError:pass
else:raise AssertionError("Distant target accepted")
print("RESULT",json.dumps({"thickness":th,"angle_defect_sum":float(curvature.sum()),"intersecting_triangle_pairs":cross["pair_count"],
 "separated_pair_count":0,"transferred_scalar":float(v[0]),"transfer_correspondence":r}))

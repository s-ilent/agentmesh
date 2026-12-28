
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
from agentmesh.reference_camera import create,pixel_projection
bpy.ops.wm.read_factory_settings(use_empty=True)
a=sys.argv[sys.argv.index("--")+1:]
report=json.loads(Path(a[0]).read_text());spec=json.loads(Path(a[1]).read_text())
world=np.asarray(list(spec["landmarks_m"].values()))
records={}
for name,c in report["cameras"].items():
    ob=create(c,name=name);actual=pixel_projection(bpy.context.scene,ob,world)
    k,r,t=map(np.asarray,(c["K"],c["R"],c["t_m"]))
    q=(world@r.T+t)@k.T;expected=q[:,:2]/q[:,2:]
    err=float(np.linalg.norm(actual-expected,axis=1).max())
    assert err<.002,(name,err)
    records[name]={"max_projection_delta_px":err,"lens_mm":ob.data.lens,
                   "resolution":[bpy.context.scene.render.resolution_x,bpy.context.scene.render.resolution_y]}
print("RESULT",json.dumps(records))

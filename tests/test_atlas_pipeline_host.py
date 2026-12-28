"""Host qualification: deterministic repeated finishing, missing/overlap controls."""

# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import sys
from pathlib import Path
import numpy as np
from agentmesh.chartmesh import raster_charts
from agentmesh.atlas import padding_map
from finish_atlas import finish
from audit_atlas_export import audit
folder=Path(sys.argv[1])
a=finish(folder/"raw",folder/"finished-repeat",12,5)
import json
b=json.loads((folder/"finished"/"finished.json").read_text())
assert a["textures"]==b["textures"] and a["audit"]==b["audit"]
tri=np.array([[[.1,.1],[.4,.1],[.1,.4]]])
for uv,ids in [(np.concatenate([tri,tri]),np.array([1,2])),
               (np.array([[[0,0],[.001,0],[0,.001]]]),np.array([1]))]:
    try:raster_charts(uv,ids,32,32)
    except ValueError:pass
    else:raise AssertionError("Invalid raster accepted")
labels=np.array([[1,1],[0,0]],dtype=np.int32)
try:padding_map(labels,np.array([[True,False],[False,False]]),1)
except ValueError:pass
else:raise AssertionError("Missing hit accepted")
print(json.dumps(audit(folder),indent=2))

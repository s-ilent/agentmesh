"""Host locality grouping and input-order invariance control."""

# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import numpy as np
from agentmesh.locality import descriptors,chunks

def run():
    ids=np.array([1,2,3,4],dtype=np.int32)
    v=np.arange(12,dtype=np.int32).reshape(4,3)
    p=np.array([[x,y,0] for x0 in [0,.01,1,1.01] for x,y in [(x0,0),(x0+.001,0),(x0,.001)]])
    l=np.array([[1,2,3,4]],np.int32)
    c={"metallic":np.array([[[0],[255],[0],[255]]],np.uint8)}
    d=descriptors(ids,v,p,l,c,{"metallic":"linear"})
    physical=chunks([4,3,2,1],d,2,0.)
    content=chunks([4,3,2,1],d,2,1.)
    assert physical==[[1,2],[3,4]] and content==[[1,3],[2,4]]
    assert chunks([1,2,3,4],d,2,1.)==content
    return {"physical":physical,"content":content,"input_order_independence":True}
if __name__=="__main__":print(run())

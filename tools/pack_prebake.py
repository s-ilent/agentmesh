"""Create a new candidate NPZ from authored unique UV charts. Never edits source."""

# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import argparse,json,hashlib
from pathlib import Path
import numpy as np
from agentmesh.uv_backends import preferred_pack
from agentmesh.chartmesh import mesh_digest

def main():
    p=argparse.ArgumentParser();p.add_argument('source');p.add_argument('candidate');p.add_argument('--size',type=int,default=512);p.add_argument('--padding',type=int,default=4);p.add_argument('--block-align',action='store_true');a=p.parse_args()
    with np.load(a.source,allow_pickle=False) as g:u,i,v,x=[g[k] for k in ('uv','chart','vertices','positions')]
    uv,ids,r=preferred_pack(x,v,u,i,size=a.size,padding=a.padding,block_align=a.block_align)
    r['source_mesh_sha256']=mesh_digest([u,i,v,x])
    dest=Path(a.candidate)
    with dest.open('xb') as f:np.savez_compressed(f,uv=uv,chart=ids,vertices=v,positions=x)
    r['candidate_sha256']=hashlib.sha256(dest.read_bytes()).hexdigest()
    with dest.with_suffix('.json').open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
    print(json.dumps(r,indent=2))
if __name__=='__main__':main()

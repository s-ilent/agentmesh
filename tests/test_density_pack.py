"""Qualify the pinned backend against a verified 0.15 detail stage.
Use a fresh output directory. Candidates are pre-bake only.
"""

# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import argparse,json,hashlib
from pathlib import Path
import numpy as np
from repack_atlas import load_stage
from agentmesh.density_pack import pack
from agentmesh.chartmesh import mesh_digest

def run(stage,split,dest):
    stage,split,dest=map(Path,(stage,split,dest));dest.mkdir(parents=True,exist_ok=True)
    if any(dest.iterdir()):raise ValueError('Use empty output directory')
    a,_,_,_=load_stage(stage);u,ids,v,p=a
    with np.load(split,allow_pickle=False) as g:
        if not np.array_equal(g['vertices'],v) or not np.array_equal(g['uv'],u) or not np.array_equal(g['positions'].astype(np.float32).astype(float),p):raise ValueError('Split not from this stage')
        tags=g['patch']
    keys=set(map(int,ids));protected={k for k in keys if np.any(tags[ids==k]!='')}
    if len(protected)!=2 or any(len(set(tags[ids==k]))!=1 for k in protected):raise ValueError('Expected two protected charts')
    required={k:8/.00102 for k in protected}
    rows=[];best=None
    for pad in (4,8,12):
        for base in (400,432,464,480,496,512):
            scales={k:1 if k in protected else base/400 for k in keys}
            try:uv,ii,r=pack(p,v,u,ids,scales,padding=pad,min_density=required)
            except ValueError as e:
                rows.append(dict(padding=pad,base=base,status='rejected',reason=str(e)));continue
            candidate=dest/f'{pad}-{base}.npz'
            np.savez_compressed(candidate,uv=uv,chart=ii,vertices=v,positions=p)
            r.update(source_mesh_sha256=mesh_digest(a),candidate_sha256=hashlib.sha256(candidate.read_bytes()).hexdigest())
            rows.append(dict(padding=pad,base=base,status='fit',report=r))
            if (pad,base)==(4,496):
                repeat,jj,_=pack(p,v,u,ids,scales,padding=pad,min_density=required)
                assert np.array_equal(uv,repeat) and np.array_equal(ii,jj)
                best=r
    assert best is not None
    negatives=[]
    for name,scales,req in [('lost_protected_density',{k:.5 if k in protected else 1 for k in keys},required),('missing_scale',{k:1 for k in keys if k not in protected},required)]:
        try:pack(p,v,u,ids,scales,padding=4,min_density=req)
        except ValueError as e:negatives.append(dict(name=name,reason=str(e)))
        else:raise AssertionError(name)
    result=dict(protected_chart_ids=sorted(protected),sweep=rows,repeat_exact=True,negative_controls=negatives)
    (dest/'sweep.json').write_text(json.dumps(result,indent=2,allow_nan=False))
    return result
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('stage');p.add_argument('split');p.add_argument('out');a=p.parse_args();print(json.dumps(run(a.stage,a.split,a.out),indent=2))

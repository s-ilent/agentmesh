"""Pre-bake candidate benchmark; do not change existing UVs or runtime topology."""

# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import argparse,json,time,subprocess
from pathlib import Path
import numpy as np
from agentmesh.uvquality import quality
from agentmesh.host import uv_audit

from agentmesh.uv_backends import chart_ids,xatlas,rust,auto

def run(source,dest,exe,size=512,pad=4):
    dest=Path(dest);dest.mkdir(exist_ok=True,parents=True)
    with np.load(source,allow_pickle=False) as g:u,ids,v,p=[g[k] for k in ('uv','chart','vertices','positions')]
    cases={'control':lambda:(u,{}),'xatlas_auto':lambda:xatlas(exe,p,v,u,ids,size,pad,False),'xatlas_pack':lambda:xatlas(exe,p,v,u,ids,size,pad,True),'uvunwrap_shape':lambda:rust(p,v,u,ids,size,pad,False,'shape'),'uvunwrap_fast':lambda:rust(p,v,u,ids,size,pad,False,'fast'),'uvunwrap_seam_constraints':lambda:rust(p,v,u,ids,size,pad,False,'shape',seams=True),'uvunwrap_pack':lambda:rust(p,v,u,ids,size,pad,True,'shape'),'uvunwrap_pack_blocks':lambda:rust(p,v,u,ids,size,pad,True,'shape',block=True),'autouv':lambda:auto(p,v,u,ids,size,pad)}
    report={}
    for k,fn in cases.items():
        t=time.perf_counter()
        try:
            uv,meta=fn();seconds=time.perf_counter()-t;uv=np.asarray(uv,np.float32).astype(float);chart=chart_ids(v,uv)
            result=dict(seconds=seconds,metadata=meta,continuous=uv_audit(uv.tolist()))
            try:result.update(quality(uv,chart,v,p,size))
            except Exception as e:result['raster_error']=str(e)
            # repeat independent call (exact stored UV comparison)
            second,_=fn();result['repeat_exact']=bool(np.array_equal(uv,np.asarray(second,np.float32).astype(float)))
            np.savez_compressed(dest/(k+'.npz'),uv=uv,chart=chart,vertices=v,positions=p)
            report[k]=result
        except Exception as e:report[k]=dict(error=str(e),seconds=time.perf_counter()-t)
        print(k,report[k],flush=True)
        (dest/'report.json').write_text(json.dumps(report,indent=2,allow_nan=False))
    return report
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('source');a.add_argument('dest');a.add_argument('xatlas');a.add_argument('--size',type=int,default=512);a.add_argument('--padding',type=int,default=4);x=a.parse_args();run(x.source,x.dest,x.xatlas,x.size,x.padding)

"""Host regression tests: conservative reuse and real hardware candidate."""

# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import json,sys
from pathlib import Path
import numpy as np
from agentmesh.chartmesh import raster_charts
from agentmesh.repack import repack,_rects,_pack
from repack_atlas import BG,SEM,load_stage

def synthetic():
    uv=[];ids=[]
    for k,(x,y) in enumerate([(4,4),(24,4),(4,24),(24,24)],1):
        a=np.array([[x,y],[x+8,y],[x+8,y+8],[x,y+8]],float)/64
        uv.extend([a[[0,1,2]],a[[0,2,3]]] if k!=4 else [a[[0,1,3]],a[[1,2,3]]]);ids.extend([k,k])
    uv=np.array(uv);ids=np.array(ids,np.int32);labels=raster_charts(uv,ids,64,64)
    c={k:np.zeros((64,64,3),np.uint8) for k in BG}
    for k,v in c.items():v[labels>0]=[100,100,100] if k!="normal" else [128,128,255]
    c["normal"][labels==3]=[160,128,250]
    return uv,ids,labels,c

def run():
    u,i,l,c=synthetic();fam={k:"same" for k in range(1,5)}
    args=(u,i,l,l>0,c,BG,SEM,fam)
    m,o,r=repack(*args,padding=2,levels=3)
    assert r["aliases"]=={1:1,2:1,3:3,4:4}
    assert r["storage_pixels"]==192 and r["physical_pixels"]==256
    m2,o2,r2=repack(*args,padding=2,levels=3)
    assert np.array_equal(m,m2) and r==r2 and all(np.array_equal(o[k],o2[k]) for k in o)
    _,_,no=repack(*args,padding=2,levels=3,reuse=False)
    assert no["storage_charts"]==4
    for channel in c:
        changed={k:v.copy() for k,v in c.items()}
        changed[channel][l==2,0]^=1
        _,_,q=repack(u,i,l,l>0,changed,BG,SEM,fam,padding=2,levels=3)
        assert q["aliases"][2]==2,channel
    failed=[]
    for name,call in [("no_fit",lambda:repack(*args,padding=32,levels=3)),
                      ("missing_hit",lambda:repack(u,i,l,np.zeros_like(l,bool),c,BG,SEM,fam,padding=2)),
                      ("missing_family",lambda:repack(u,i,l,l>0,c,BG,SEM,{1:"same"},padding=2))]:
        try:call()
        except ValueError:failed.append(name)
        else:raise AssertionError(name)
    return dict(synthetic=r,negative_controls=failed,per_channel_mutation_rejected=list(c),deterministic=True)

def hardware(source):
    a,l,h,c=load_stage(source)
    fam={int(k):str(tuple(map(int,(c["albedo"][l==k].mean(0)//32))))+":"+str(int(c["metallic"][l==k].mean()//64)) for k in np.unique(l) if k}
    rect,aliases=_rects(a[0],a[1],l,c,fam,True)
    fits={mode:{p:_pack(rect,aliases,l.shape[1],l.shape[0],p,mode) is not None for p in range(1,9)} for mode in ("family","size")}
    variants={}
    for mode in ("family","size"):
        for ext in (False,True):
            _,_,r=repack(a[0],a[1],l,h,c,BG,SEM,fam,padding=2,mode=mode,levels=5,extend_padding=ext)
            variants[mode+("-extended" if ext else "-reserved")]=r
    return dict(families=fam,fit_matrix=fits,variants=variants,decision="retain original default; candidate normal mip regressions")
if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser();parser.add_argument("stage",nargs="?")
    parser.add_argument("--report",type=Path,default=Path("repack-qualification.json"))
    args=parser.parse_args()
    report=run()
    if args.stage:report["hardware"]=hardware(args.stage)
    args.report.write_text(json.dumps(report,indent=2,allow_nan=False)+"\\n")
    print("PASS:",args.report)

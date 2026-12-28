"""Reproduce assembled-space hardware packing comparison and preview audit."""

# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import sys,json
from pathlib import Path
import numpy as np
from repack_atlas import load_stage,locality_positions,candidate,BG,SEM
from agentmesh.repack import repack,compare_mip_reports,_rects
from agentmesh.locality import descriptors
from agentmesh.hierarchy import hierarchical_pack
from certify_candidate import certify
from audit_atlas_export import audit

def prepare(out):
    a,l,h,c=load_stage(out/"raw")
    p=locality_positions(out/"raw",a)
    assert np.allclose(np.ptp(p,axis=0),[.18,.10,.0376],atol=1e-6)
    f={int(k):str(tuple(map(int,c["albedo"][l==k].mean(0)//32)))+":"+str(int(c["metallic"][l==k].mean()//64)) for k in np.unique(l) if k}
    rect,aliases=_rects(a[0],a[1],l,c,f,True)
    fit=[];variants={}
    _,_,base=repack(a[0],a[1],l,h,c,BG,SEM,f,padding=2,mode="family",levels=5)
    for ew in (0.,.5,1.):
        desc=descriptors(a[1],a[2],p,l,c,SEM,edge_weight=ew)
        for n in (2,4,8,16):
            for pad in (2,1,0):
                places,_=hierarchical_pack(rect,aliases,512,512,pad,subgroup_size=n,beam_width=32,descriptors=desc,content_weight=.5)
                fit.append(dict(edge=ew,subgroup=n,padding=pad,fit=places is not None))
        _,_,r=repack(a[0],a[1],l,h,c,BG,SEM,f,padding=1,mode="hierarchy",levels=5,subgroup_size=2,vertices=a[2],positions=p,edge_weight=ew)
        variants[str(ew)]={"report":r,"comparison":compare_mip_reports(base,r)}
    candidate(out/"raw",out/"candidate",f,mode="hierarchy",padding=1,levels=5,subgroup_size=2,edge_weight=1.)
    certify(out/"raw",out/"candidate")
    report=dict(staged_extent=np.ptp(a[3],axis=0).tolist(),assembled_extent=np.ptp(p,axis=0).tolist(),fit=fit,baseline=base,variants=variants,preview_edge_weight=1.)
    (out/"comparison.json").write_text(json.dumps(report,indent=2,allow_nan=False))
    return report

if __name__=="__main__":
    out=Path(sys.argv[2]).resolve()
    if sys.argv[1]=="prepare":prepare(out)
    elif sys.argv[1]=="audit":
        (out/"finished").symlink_to(out/"candidate",target_is_directory=True)
        print(json.dumps(audit(out),indent=2))
    else:raise ValueError("Expected prepare or audit")

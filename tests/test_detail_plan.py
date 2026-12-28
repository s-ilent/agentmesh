"""Group vs separate pre-bake candidate preparation, same physical requests.
Run extract_detail_source.py against the 0.14 preferred-pack stage first.
"""

# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import argparse,hashlib,json
from pathlib import Path
import numpy as np
from agentmesh.detail_plan import DetailRequest,plan,screw_slot_requirement
from agentmesh.detail_split import split
from agentmesh.surface_stamps import Stamp,screw
from agentmesh.density_pack import pack
from test_detail_plan_stamps import SPECS

def prepare(source,dest,*,grouped,background=448,padding=4,reserved=False):
    source,dest=Path(source),Path(dest)
    dest.mkdir(parents=True,exist_ok=True)
    if any(dest.iterdir()):raise ValueError("Expected empty destination")
    with np.load(source,allow_pickle=False) as g:a={k:g[k] for k in g.files}
    args=[a[k] for k in ("positions","vertices","uv","uv1","corner_normals","smooth","assembly_offsets")]
    p=a["positions"]+a["assembly_offsets"];t=p[a["vertices"]]
    gn=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]);gn/=np.linalg.norm(gn,axis=1)[:,None]
    faces=tuple(map(int,np.flatnonzero((abs(t[:,:,2]-.0288).max(1)<2e-6)&(gn[:,2]>.999))))
    assert len(faces)==2
    req=[DetailRequest(Stamp(k,c,(1.,0.,0.),(0.,1.,0.),(.004,.004),faces,screw(.003,angle=angle)),(screw_slot_requirement(.003),)) for k,c,angle in SPECS]
    patches,report=plan(t,req,group=grouped)
    pp,rr=plan(t,list(reversed(req)),group=grouped)
    assert report==rr
    # Explicit negative controls: overlap, obstructed stamp, outside receiver,
    # and too large to fit staging cells.
    neg=[]
    from dataclasses import replace
    for name,rs,kwargs in [
        ("overlap",[req[0],replace(req[1],stamp=replace(req[1].stamp,center=req[0].stamp.center))],{}),
        ("blocked",[replace(req[0],stamp=replace(req[0].stamp,center=(.052,.005,.0288)))],{}),
        ("outside",[replace(req[0],stamp=replace(req[0].stamp,center=(.2,0,.0288)))],{}),
        ("no_cell",req,{"base_px":496,"guard_px":8})]:
        try:plan(t,rs,**kwargs)
        except ValueError as e:neg.append(dict(name=name,reason=str(e)))
        else:raise AssertionError(name)
    out,sr=split(*args,patches)
    byid={q["id"]:q["budget"]["minimum_density_px_m"] for q in report["patches"]}
    keys=set(map(int,out["chart"]));required={}
    for k in keys:
        tags=set(out["patch"][out["chart"]==k])
        if tags!={""}:
            if len(tags)!=1:raise ValueError("Mixed chart protection tags")
            required[k]=byid[next(iter(tags))]
    if reserved:
        r={"mode":"reserved","quality":{"occupied":sr["occupied"]}}
    else:
        scales={k:1 if k in required else background/400 for k in keys}
        uv,ids,r=pack(out["positions"].astype(np.float32).astype(float),out["vertices"],out["uv"],out["chart"],scales,padding=padding,min_density=required)
        out.update(uv=uv,chart=ids)
    (dest/"source.npz").write_bytes(source.read_bytes())
    np.savez_compressed(dest/"split.npz",**out)
    sr.update(source_npz_sha256=hashlib.sha256((dest/"source.npz").read_bytes()).hexdigest(),split_npz_sha256=hashlib.sha256((dest/"split.npz").read_bytes()).hexdigest())
    (dest/"split.json").write_text(json.dumps(sr,indent=2,allow_nan=False))
    result=dict(planning=report,split=sr,packing=r,negative_controls=neg,order_independent=True)
    (dest/"plan-report.json").write_text(json.dumps(result,indent=2,allow_nan=False))
    return result
if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("source");ap.add_argument("destination")
    ap.add_argument("--grouped",action="store_true");ap.add_argument("--background",type=int,default=448)
    ap.add_argument("--padding",type=int,default=4);ap.add_argument("--reserved",action="store_true")
    a=ap.parse_args();print(json.dumps(prepare(a.source,a.destination,grouped=a.grouped,background=a.background,padding=a.padding,reserved=a.reserved),indent=2,allow_nan=False))

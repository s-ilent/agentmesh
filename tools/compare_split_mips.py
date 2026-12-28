"""Compare rebaked subdivisions on original control surface samples.

Use explicit parent triangle / barycentric correspondence from detail_split.
Unstamped maps only; compare each layout to its own mip 0 for mip loss, and
color/scalars to common control mip 0. Normals have different tangent frames.
"""

# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import argparse,json
from pathlib import Path
import numpy as np
from repack_atlas import load_stage,BG,SEM
from agentmesh.atlas import padding_map,apply_padding,_decode,_sample,_err,_stats,_blocks,_ownership

def run(control,candidates,levels=5):
    control=Path(control)
    a,l,h,c=load_stage(control);u,ids,v,p=a;size=l.shape[0]
    m=padding_map(l,h,12);layouts=[("control",a,m[0],apply_padding(c,m,BG),None)]
    for name,stage,split in candidates:
        b,ll,hh,cc=load_stage(stage);mm=padding_map(ll,hh,12)
        with np.load(split,allow_pickle=False) as g:
            parent=g["parent"];B=g["barycentric"]
            if not np.array_equal(g["uv"],b[0]) or not np.array_equal(g["vertices"],b[2]) or not np.array_equal(g["positions"].astype(np.float32).astype(float),b[3]):raise ValueError("Split does not match stage")
        if parent.shape!=(len(b[0]),) or parent.dtype.kind not in "iu" or np.any(parent<0) or np.any(parent>=len(v)) or B.shape!=(len(parent),3,3) or not np.isfinite(B).all() or np.min(B)<-1e-8 or np.max(abs(B.sum(2)-1))>1e-8:
            raise ValueError("Invalid source correspondence")
        if np.max(abs(B@p[v[parent]]-b[3][b[2]]))>3e-7:raise ValueError("Physical correspondence mismatch")
        layouts.append((name,b,mm[0],apply_padding(cc,mm,BG),(parent,B)))
    ys=[];xs=[];tri=[];bary=[]
    for i,t in enumerate(u):
        t=t*size;lo=np.maximum(0,np.floor(t.min(0)).astype(int));hi=np.minimum(size,np.ceil(t.max(0)).astype(int))
        xx,yy=np.meshgrid(np.arange(lo[0],hi[0])+.5,np.arange(lo[1],hi[1])+.5)
        q=np.column_stack((xx.ravel(),yy.ravel()));z=(q-t[0])@np.linalg.inv(t[1:]-t[0]);b=np.column_stack((1-z.sum(1),z));keep=(b>=-1e-10).all(1)
        ys.extend((q[keep,1]-.5).astype(int));xs.extend((q[keep,0]-.5).astype(int));tri.extend([i]*int(keep.sum()));bary.extend(b[keep])
    _,first=np.unique(np.asarray(ys)*size+np.asarray(xs),return_index=True);tri=np.asarray(tri)[first];bary=np.asarray(bary)[first]
    if len(tri)!=int((l>0).sum()):raise ValueError("Control raster count mismatch")
    valid=np.ones(len(tri),bool);uvs=[];wanted_ids=[];excluded={}
    for name,b,owner,maps,relation in layouts:
        if relation is None:uv=np.einsum("ni,nij->nj",bary,u[tri]);wanted=ids[tri]
        else:
            parent,B=relation;uv=np.full((len(tri),2),np.nan);wanted=np.zeros(len(tri),np.int32)
            for i in np.unique(tri):
                loc=np.flatnonzero(tri==i)
                for k in np.flatnonzero(parent==i):
                    remaining=loc[wanted[loc]==0]
                    if not len(remaining):break
                    q=bary[remaining]@np.linalg.inv(B[k])
                    ok=(q>=-1e-8).all(1);sel=remaining[ok]
                    uv[sel]=q[ok]@b[0][k];wanted[sel]=b[1][k]
            if not np.isfinite(uv).all() or np.any(wanted==0):raise ValueError("Missing split correspondence")
        hh,ww=owner.shape;ix=np.clip(np.floor(uv[:,0]*ww).astype(int),0,ww-1);iy=np.clip(np.floor((1-uv[:,1])*hh).astype(int),0,hh-1)
        good=owner[iy,ix]==wanted;valid&=good;excluded[name]=int((~good).sum());uvs.append(uv);wanted_ids.append(wanted)
    if not valid.any():raise ValueError("No shared valid samples")
    physical=ids[tri[valid]];common={};reports={}
    for j,(name,b,owner,maps,_) in enumerate(layouts):
        uv=uvs[j][valid];wanted=wanted_ids[j][valid];rows=[dict(mip=i,channels={}) for i in range(levels+1)]
        own=_ownership(owner,wanted,uv,levels,physical)
        for i,row in enumerate(rows):row["ownership"]=own[i]
        for k,kind in SEM.items():
            img=_decode(maps[k],kind);ref=_sample(img,uv)
            if j==0:common[k]=ref
            for i,row in enumerate(rows):
                val=_sample(img,uv);res={"self_mip_error":_stats(_err(val,ref,kind),physical,None)}
                if kind!="normal":res["common_control_error"]=_stats(_err(val,common[k],kind),physical,None)
                row["channels"][k]=res
                if i<levels:img=_blocks(img).mean((1,3))
        reports[name]=rows
    return dict(control_samples=len(tri),common_samples=int(valid.sum()),excluded_per_layout=excluded,levels=reports,normal_comparison="own mip0 only, distinct tangent frames",padding_radius=12,stamped=False)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("output");p.add_argument("control");p.add_argument("--candidate",action="append",nargs=3,required=True,metavar=("NAME","STAGE","SPLIT"));a=p.parse_args()
    Path(a.output).write_text(json.dumps(run(a.control,a.candidate),indent=2,allow_nan=False))

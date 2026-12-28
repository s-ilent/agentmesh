"""Compare rebaked candidates on corresponding control texel-centre surface samples.
Normals are compared to each layout's own mip-0 sample (tangent frames differ).
All channels get a self-relative mip error; scalar/color also get common control
mip-0 error. Report and exclude samples whose nearest owner is not the expected
chart in ANY layout. This is not rendered equivalence or Unity compression.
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

def run(sources,levels=5):
    layouts=[]
    for path in sources:
        a,l,h,c=load_stage(path);m=padding_map(l,h,12)
        layouts.append((a,m[0],apply_padding(c,m,BG)))
    a,_,_=layouts[0];u,ids,v,p=a;size=layouts[0][1].shape[0]
    ys=[];xs=[];tri=[];bary=[]
    for i,t in enumerate(u):
        t=t*size;lo=np.maximum(0,np.floor(t.min(0)).astype(int));hi=np.minimum(size,np.ceil(t.max(0)).astype(int))
        xx,yy=np.meshgrid(np.arange(lo[0],hi[0])+.5,np.arange(lo[1],hi[1])+.5)
        q=np.column_stack((xx.ravel(),yy.ravel()));z=(q-t[0])@np.linalg.inv((t[1:]-t[0]).T).T
        b=np.column_stack((1-z.sum(1),z));keep=(b>=-1e-10).all(1)
        ys.extend((q[keep,1]-.5).astype(int));xs.extend((q[keep,0]-.5).astype(int));tri.extend([i]*int(keep.sum()));bary.extend(b[keep])
    # A shared triangle edge may occur twice. Keep first deterministic face.
    _,first=np.unique(np.asarray(ys)*size+np.asarray(xs),return_index=True);tri=np.asarray(tri)[first];bary=np.asarray(bary)[first]
    samples=len(tri);valid=np.ones(samples,bool);uvs=[];owner_ids=[];excluded=[]
    for b,owner,maps in layouts:
        assert np.array_equal(b[2],v) and np.array_equal(b[3],p)
        uv=np.einsum('ni,nij->nj',bary,b[0][tri]);wanted=b[1][tri]
        hh,ww=owner.shape;ix=np.clip(np.floor(uv[:,0]*ww).astype(int),0,ww-1);iy=np.clip(np.floor((1-uv[:,1])*hh).astype(int),0,hh-1)
        good=owner[iy,ix]==wanted;valid&=good;excluded.append(int((~good).sum()));uvs.append(uv);owner_ids.append(wanted)
    if not valid.any():raise ValueError('No common valid samples')
    physical=ids[tri[valid]];reports={};common={}
    for j,(b,owner,maps) in enumerate(layouts):
        uv=uvs[j][valid];wanted=owner_ids[j][valid];rows=[dict(mip=i,channels={}) for i in range(levels+1)]
        own=_ownership(owner,wanted,uv,levels,physical)
        for i,row in enumerate(rows):row['ownership']=own[i]
        for k,kind in SEM.items():
            img=_decode(maps[k],kind);ref=_sample(img,uv)
            if j==0:common[k]=ref
            for i,row in enumerate(rows):
                val=_sample(img,uv);res={'self_mip_error':_stats(_err(val,ref,kind),physical,None)}
                if kind!='normal':res['common_control_error']=_stats(_err(val,common[k],kind),physical,None)
                row['channels'][k]=res
                if i<levels:img=_blocks(img).mean((1,3))
        reports[str(sources[j])]=rows
    return dict(control_samples=samples,common_samples=int(valid.sum()),excluded_per_layout=excluded,levels=reports,normal_comparison='own mip0 only, distinct tangent frames',padding_radius=12)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('output');p.add_argument('sources',nargs='+');a=p.parse_args();Path(a.output).write_text(json.dumps(run(a.sources),indent=2,allow_nan=False))

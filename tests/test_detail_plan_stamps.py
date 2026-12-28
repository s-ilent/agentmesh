"""Compare identical physical screws on separate and grouped protected patches."""

# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import sys,json
from pathlib import Path
import numpy as np
from agentmesh.surface_stamps import Stamp,screw
from agentmesh.stamp_glb import read,write
from agentmesh.atlas import srgb_decode,_sample

SPECS=[("screw1",(-.071,.021,.0288),.3),("screw_near",(-.0605,.021,.0288),.7),("screw2",(.071,-.020,.0288),1.2)]
def run(source,destination):
    d,b,a,i,images,maps=read(source);p=a["POSITION"][i];gn=np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0]);gn/=np.linalg.norm(gn,axis=1)[:,None]
    faces=tuple(map(int,np.flatnonzero((abs(p[:,:,1]-.0288).max(1)<2e-6)&(gn[:,1]>.999))))
    u=(1.,0.,0.);v=(0.,0.,-1.)
    stamps=[Stamp(k,(c[0],c[2],-c[1]),u,v,(.004,.004),faces,screw(.003,angle=angle)) for k,c,angle in SPECS]
    r=write(source,destination,stamps,supersample=8,gutter=12)
    pts=[]
    for s,(_,_,angle) in zip(stamps,SPECS):
        c=np.array(s.center);off=.003*.43*(-np.sin(angle)*np.array(u)+np.cos(angle)*np.array(v));pts.extend([c,c+off,c-off])
    coords=[]
    for pt in pts:
        for f in faces:
            t=p[f].astype(float);B=np.linalg.lstsq((t[1:]-t[0]).T,pt-t[0],rcond=None)[0];B=np.r_[1-B.sum(),B]
            if B.min()>=-1e-8 and np.linalg.norm(B@t-pt)<2e-6:
                uv=B@a["TEXCOORD_0"][i[f]];uv[1]=1-uv[1];coords.append(uv);break
        else:raise ValueError("Missing contrast sample")
    uv=np.array(coords)
    im=srgb_decode(read(destination)[-1]["albedo"]/255.)
    rows=[]
    for mip in range(5):
        vals=_sample(im,uv).reshape(len(stamps),3,3).mean(2);delta=vals[:,1:].mean(1)-vals[:,0]
        rows.append(dict(mip=mip,slot_contrast=delta.tolist(),above_0_02=int((delta>.02).sum())))
        H,W=im.shape[:2];im=im.reshape(H//2,2,W//2,2,3).mean((1,3))
    r["mip_contrast"]=rows
    return r
if __name__=="__main__":print(json.dumps(run(sys.argv[1],sys.argv[2]),indent=2,allow_nan=False))

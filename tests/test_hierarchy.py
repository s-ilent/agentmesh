"""Hierarchy controls, same-source paired mip comparison, and scale test."""

# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import json,time
from pathlib import Path
import numpy as np
from agentmesh.hierarchy import hierarchical_pack,morton
from agentmesh.repack import repack,sweep_hierarchy
from agentmesh.chartmesh import raster_charts
from test_repack import run as previous_controls,synthetic
from repack_atlas import BG,SEM

def overlap(a,b):
    x,y,w,h=a;X,Y,W,H=b
    return min(x+w,X+W)>max(x,X) and min(y+h,Y+H)>max(y,Y)

def inside(a,b):
    x,y,w,h=a;X,Y,W,H=b
    return X<=x and Y<=y and x+w<=X+W and y+h<=Y+H

def check_blocks(rects,places,meta,aliases,w,h,pad):
    blocks=meta["blocks"]
    family_rects=[v["rect"] for v in blocks.values()]
    assert all(inside(a,(0,0,w,h)) for a in family_rects)
    assert not any(overlap(a,b) for j,a in enumerate(family_rects) for b in family_rects[j+1:])
    seen=[]
    for family,block in blocks.items():
        subs=block["subgroups"]
        assert all(inside(s["rect"],block["rect"]) for s in subs)
        assert not any(overlap(a["rect"],b["rect"]) for j,a in enumerate(subs) for b in subs[j+1:])
        groups=sorted((s["charts"] for s in subs),key=lambda k:(morton(rects[k[0]]["x"]+rects[k[0]]["X"],rects[k[0]]["y"]+rects[k[0]]["Y"]),k[0]))
        flat=[k for g in groups for k in g]
        expected=sorted([k for k,q in rects.items() if aliases[k]==k and q["family"]==family],key=lambda k:(morton(rects[k]["x"]+rects[k]["X"],rects[k]["y"]+rects[k]["Y"]),k))
        assert flat==expected
        for sub in subs:
            assert len(sub["charts"])<=meta["subgroup_size"]
            padded=[]
            for k in sub["charts"]:
                q=rects[k];x,y=places[k]
                r=(x-pad,y-pad,q["X"]-q["x"]+2*pad,q["Y"]-q["y"]+2*pad)
                assert inside(r,sub["rect"])
                padded.append(r);seen.append(k)
            assert not any(overlap(a,b) for j,a in enumerate(padded) for b in padded[j+1:])
    assert sorted(seen)==sorted(places)==sorted(k for k in rects if aliases[k]==k)

def appearance_fixture():
    rng=np.random.default_rng(19);u=[];ids=[];fam={}
    for j in range(24):
        k=j+1;x=4+(j%6)*20;y=4+(j//6)*20
        w=int(rng.integers(10,17));h=int(rng.integers(8,15))
        a=np.array([[x,y],[x+w,y],[x+w,y+h],[x,y+h]],float)/128
        u.extend([a[[0,1,2]],a[[0,2,3]]]);ids.extend([k,k])
        fam[k]=["plastic","metal","rubber"][j%3]
    u=np.array(u);ids=np.array(ids,np.int32);l=raster_charts(u,ids,128,128)
    c={k:np.zeros((128,128,3),np.uint8) for k in BG}
    for k,f in fam.items():
        mask=l==k
        c["albedo"][mask]={"plastic":[170,156,130],"metal":[145,156,162],"rubber":[34,38,40]}[f]
        c["metallic"][mask]=255 if f=="metal" else 0
        c["roughness"][mask]={"plastic":135,"metal":65,"rubber":210}[f]
        c["normal"][mask]=[128+((k%4)-2)*11,128+((k%3)-1)*14,253]
    return u,ids,l,c,fam

def main():
    previous=previous_controls()
    u,i,l,c=synthetic();fam={k:"same" for k in range(1,5)}
    args=(u,i,l,l>0,c,BG,SEM,fam)
    m,o,r=repack(*args,padding=2,levels=3,mode="hierarchy",subgroup_size=2)
    m2,o2,r2=repack(*args,padding=2,levels=3,mode="hierarchy",subgroup_size=2)
    assert r==r2 and np.array_equal(m,m2) and all(np.array_equal(o[k],o2[k]) for k in o)
    assert r["aliases"]=={1:1,2:1,3:3,4:4}
    assert r["storage_pixels"]==192 and r["physical_pixels"]==256
    for channel in c:
        changed={k:v.copy() for k,v in c.items()};changed[channel][l==2,0]^=1
        _,_,q=repack(u,i,l,l>0,changed,BG,SEM,fam,padding=2,levels=3,mode="hierarchy",subgroup_size=2)
        assert q["aliases"][2]==2
    try:repack(*args,padding=32,levels=3,mode="hierarchy")
    except ValueError as e:assert str(e).startswith("No fit")
    else:raise AssertionError("Impossible layout accepted")
    u,i,l,c,fam=appearance_fixture()
    sweep=sweep_hierarchy(u,i,l,l>0,c,BG,SEM,fam,padding=2,levels=5,reuse=False,subgroup_sizes=(2,3,4,6,8))
    assert all(not v["comparison"]["eligible"] for v in sweep["variants"].values())
    rng=np.random.default_rng(23);rects={}
    for j in range(273):
        x,y=(j%18)*26,(j//18)*26;w,h=map(int,rng.integers(8,21,size=2))
        rects[j+1]={"x":x,"y":y,"X":x+w,"Y":y+h,"family":f"family-{j%9}"}
    aliases={k:k for k in rects}
    t=time.monotonic();places,meta=hierarchical_pack(rects,aliases,512,512,2)
    seconds=time.monotonic()-t
    assert places is not None;check_blocks(rects,places,meta,aliases,512,512,2)
    assert hierarchical_pack(dict(reversed(list(rects.items()))),aliases,512,512,2)==(places,meta)
    report=dict(previous_repack_controls="pass",reuse_controls="pass",deterministic="pass",
                impossible_layout_rejected=True,appearance={"charts":24,"pixels":int((l>0).sum()),"resolution":128,"sweep":sweep},
                scale={"charts":273,"resolution":512,"seconds":seconds,"metadata":meta,"containment_and_nonoverlap":"pass","input_order_independence":"pass"},
                hardware="not rerun: raw verified stage unavailable",blender_export="not rerun")
    return report

if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser();p.add_argument("--report",required=True,help="External output report path")
    a=p.parse_args();r=main();Path(a.report).write_text(json.dumps(r,indent=2,allow_nan=False)+"\n")
    print("PASS:",a.report)

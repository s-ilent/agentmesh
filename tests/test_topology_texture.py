
# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import json
from pathlib import Path
import numpy as np,trimesh
from agentmesh.planar_topology import simplify
from agentmesh.seam_overlay import split
from agentmesh.texture_tiles import generate,mask
from agentmesh.profiles import polygon,extrude
from agentmesh.cad import build,tessellate

def run():
    root=_ROOT/"examples"
    cube=trimesh.creation.box(extents=[.12,.08,.04]);p,f=cube.vertices,cube.faces
    for _ in range(3):p,f=trimesh.remesh.subdivide(p,f)
    # Split one coplanar face into two explicit material/feature labels.
    t=p[f];cent=t.mean(1);labels=np.where((abs(cent[:,2]-.02)<1e-10)&(cent[:,0]>0),1,0)
    v,g,c,plain=simplify(p,f)
    vv,gg,cc,labeled=simplify(p,f,labels=labels)
    assert len(g)<len(gg)<len(f)
    assert np.all(vv[gg[cc==1]][:,:,0]>=-1e-12)
    assert np.allclose(vv[gg[cc==1]][:,:,2],.02)
    assert plain["protected_boundary_edges"]==96
    s=extrude(polygon([(0,0),(1,0),(1,1),(0,1)], [[(.3,.3),(.3,.7),(.7,.7),(.7,.3)]]),.1)
    a,b=np.asarray(s["vertices"]),np.asarray(s["faces"])
    for _ in range(2):a,b=trimesh.remesh.subdivide(a,b)
    _,_,_,hole=simplify(a,b)
    assert hole["triangles"]<hole["source_triangles"] and any(x["holes"] for x in hole["patch_records"])
    s=json.loads((root/"seam-overlay.json").read_text());a=s["source"];b=s["target"]
    def overlay(**kw):return split(a["parameter_uv"],a["faces"],a["charts"],a["corner_values"],b["parameter_uv"],b["faces"],b["vertices_m"],**kw)
    o,r=overlay()
    assert r["output_triangles"]==6 and r["max_target_area_error_m2"]<1e-12
    vals=o["parameter_uv"][o["faces"]].copy();vals[o["chart"]==2]+=2
    assert np.allclose(vals,o["corner_values"],rtol=0,atol=1e-10)
    assert np.allclose(o["vertices"][:,2],o["vertices"][:,0]*.1)
    # Verify seam value discontinuity at shared vertices is retained.
    seam=np.flatnonzero(abs(o["parameter_uv"][:,0]-.5)<1e-10)
    for i in seam:
        ids,j=np.nonzero(o["faces"]==i)
        assert set(o["chart"][ids])=={1,2}
    cad=build(json.loads((root/"cad-variable-fillet.json").read_text()))
    fillet={k:tessellate(cad,linear_mm=t,angular_rad=a) for k,t,a in [("high",.025,.08),("low",.25,.35)]}
    assert fillet["high"]["triangle_count"]>fillet["low"]["triangle_count"]
    assert all(v["relative_volume_error"]<.001 for v in fillet.values())
    tex={}
    x,y=np.meshgrid((np.arange(64)+.5)/64,(np.arange(64)+.5)/64)
    for kind in ["noise","grain","weave","brick"]:
        m={"kind":kind,"cells":[8,8],"seed":17}
        v=mask(m,x,y,64,64)
        assert np.max(abs(v-mask(m,x+1,y,64,64)))<1e-12
        assert np.max(abs(v-mask(m,x,y+1,64,64)))<1e-12
    for name in ["brushed","fabric","masonry"]:
        cfg=json.loads((root/("texture-"+name+".json")).read_text())
        maps,rep=generate(cfg);again,_=generate(cfg)
        assert all(np.array_equal(v,again[k]) for k,v in maps.items())
        assert np.array_equal(maps["metallic_roughness"][:,:,1],maps["roughness"])
        assert np.array_equal(maps["metallic_roughness"][:,:,2],maps["metallic"])
        assert np.unique(maps["normal"].reshape(-1,3),axis=0).shape[0]>5
        n=maps["normal"].astype(float)/127.5-1
        assert abs(np.linalg.norm(n,axis=-1)-1).max()<.008
        tex[name]=rep
    neg=[]
    def reject(name,fn):
        try:fn()
        except ValueError as e:neg.append(dict(test=name,reason=str(e)))
        else:raise AssertionError(name)
    reject("overlay budget",lambda:overlay(max_triangles=1))
    reject("open solid",lambda:simplify(cube.vertices,cube.faces[1:]))
    reject("duplicate CAD selection",lambda:build({"kind":"box","dimensions":[80,50,20],"operations":[{"kind":"variable_fillet","selections":[{"edges":"|Z","radius_mm":1},{"edges":"|Z","radius_mm":2}]}]}))
    reject("nonperiodic weave counts",lambda:mask({"kind":"weave","cells":[7,8]},x,y,64,64))
    return dict(planar=plain,labeled=labeled,holed=hole,seam_overlay=r,fillet={k:{a:b for a,b in v.items() if a not in ("vertices","faces")} for k,v in fillet.items()},textures=tex,negative_controls=neg)
if __name__=="__main__":print(json.dumps(run(),indent=2,allow_nan=False))

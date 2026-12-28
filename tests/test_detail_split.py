"""Reproduce detail allocation using the staged 0.14 preferred-pack hardware."""

# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import sys,json,hashlib
from pathlib import Path
import numpy as np
from agentmesh.detail_split import Patch,split
from agentmesh.uv_backends import preferred_pack

def prepare(folder):
    folder=Path(folder);source=folder/"source.npz"
    with np.load(source,allow_pickle=False) as g:a={k:g[k] for k in g.files}
    p=a["positions"]+a["assembly_offsets"];t=p[a["vertices"]]
    gn=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]);gn/=np.linalg.norm(gn,axis=1)[:,None]
    faces=tuple(map(int,np.flatnonzero((abs(t[:,:,2]-.0288).max(1)<2e-6)&(gn[:,2]>.999))))
    assert len(faces)==2
    def patch(id,c,origin):
        return Patch(id,c,(1.,0.,0.),(0.,1.,0.),(.005,.005),faces,
                    ({"id":"slot","width_m":.00102,"mip":3,"min_texels":1.},),origin)
    patches=[patch("screw1",(-.071,.021,.0288),(416,0)),patch("screw2",(.071,-.020,.0288),(416,96))]
    args=[a[k] for k in ("positions","vertices","uv","uv1","corner_normals","smooth","assembly_offsets")]
    out,r=split(*args,patches)
    shared=sorted(set(a["vertices"][faces[0]])&set(a["vertices"][faces[1]]))
    cross=patch("crossing",tuple(p[shared].mean(0)),(416,0))
    _,cr=split(*args,[cross]);assert cr["patches"][0]["triangles"]==4
    # No silent loss of physical coverage or conflicts in atlas reservations.
    negative=[]
    for name,items in [
        ("outside_receiver",[patch("bad",(.2,0,.0288),(416,0))]),
        ("overlapping_cells",[patches[0],patch("bad",(.071,-.020,.0288),(416,0))]),
        ("overlapping_footprints",[patches[0],patch("bad",(-.071,.021,.0288),(416,96))]),
        ("overlaps_base",[patch("bad",(-.071,.021,.0288),(0,0))])]:
        try:split(*args,items)
        except ValueError:negative.append(name)
        else:raise AssertionError(name)
    repeat,_=split(*args,patches)
    assert all(np.array_equal(out[k],v) for k,v in repeat.items())
    def density(uv):
        rows={}
        for s in patches:
            sel=out["patch"]==s.id
            xy=(out["positions"]+out["assembly_offsets"])[out["vertices"][sel]][...,:2]
            J=np.linalg.solve(xy[:,1:]-xy[:,:1],512*(uv[sel,1:]-uv[sel,:1]))
            rows[s.id]=float(np.linalg.svd(J,compute_uv=False).min())
        return rows
    uv,ids,trial=preferred_pack(out["positions"],out["vertices"],out["uv"],out["chart"],size=512,padding=4)
    target=r["patches"][0]["budget"]["minimum_density_px_m"]
    d=density(uv);reserved=density(out["uv"])
    assert min(reserved.values())>=target
    # Record backend behavior, do not assume all future engine versions normalize.
    r.update(full_uvunwrap_trial={"quality":trial["quality"],"patch_density_px_m":d,"required_px_m":target,
                   "meets_density":min(d.values())>=target,"used":False},
             reserved_patch_density_px_m=reserved,crossing_diagonal=cr,negative_controls=negative,deterministic=True)
    with (folder/"split.npz").open("xb") as file:np.savez_compressed(file,**out)
    for name in ("source","split"):r[name+"_npz_sha256"]=hashlib.sha256((folder/(name+".npz")).read_bytes()).hexdigest()
    (folder/"split.json").write_text(json.dumps(r,indent=2,allow_nan=False))
    return r
if __name__=="__main__":print(json.dumps(prepare(sys.argv[1]),indent=2))

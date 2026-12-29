"""Use the original AutoUV chart merge and ARAP refinement on an existing CAD mesh.

Geometry-only candidate. Disable proximity welding; verify all triangle corners
and orientation survive, independently audit atlas coverage and report distortion.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import numpy as np
import trimesh
import autouv
from autouv.mesh import Mesh
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from agentmesh.host import uv_audit

p=argparse.ArgumentParser(description=__doc__)
p.add_argument("asset",type=Path)
p.add_argument("out",type=Path)
a=p.parse_args()
a.out.mkdir(parents=True,exist_ok=False)
digest=hashlib.sha256(a.asset.read_bytes()).hexdigest()
m=trimesh.load_scene(a.asset,process=False).to_mesh()
m.visual=trimesh.visual.ColorVisuals(mesh=m)
# Exact coincident-position welding only, so UV seams don't impose artificial
# chart cuts. No tolerance-based merges or vertex movement.
vertices,indices=np.unique(np.asarray(m.vertices),axis=0,return_inverse=True)
faces=indices[np.asarray(m.faces)]
assert np.all(np.linalg.norm(np.cross(vertices[faces[:,1]]-vertices[faces[:,0]],vertices[faces[:,2]]-vertices[faces[:,0]]),axis=1)>0)
mesh=Mesh(vertices,faces)
# AutoUV groups faces by chart; compare oriented triangle multisets, not order.
def canonical(v,f):
    t=v[f]
    rows=[]
    for tri in t:
        row=min(tuple(np.roll(tri,-k,axis=0).ravel()) for k in range(3))
        rows.append(row)
    return sorted(rows)
original=canonical(vertices,faces)
rows={}
for name,settings in [("initial",dict(refine=False,arap_iters=0)),
                      ("refined",dict(refine=True,refine_target_faces=80,arap_iters=4))]:
    result=autouv.unwrap(mesh,weld=False,max_cone_deg=50,resolution=1024,padding_texels=4,**settings)
    assert canonical(result.vertices,result.faces)==original
    audit=uv_audit(result.uv[result.faces])
    # Independently detect mirrored/degenerate faces, not just upstream counters.
    t=result.uv[result.faces]
    u=t[:,1]-t[:,0];v=t[:,2]-t[:,0]
    signed=u[:,0]*v[:,1]-u[:,1]*v[:,0]
    assert np.isfinite(signed).all()
    assert result.stats["flipped_triangles"]==0
    assert audit["outside"]==audit["degenerate"]==audit["overlap_pairs"]==0,audit
    # Per-chart signs must be consistent. All-negative chart orientation is
    # reported separately rather than confusing a whole-chart flip with folds.
    mixed=0;negative=0
    for c in np.unique(result.face_chart):
        s=signed[result.face_chart==c]
        mixed+=int(np.any(s>0) and np.any(s<0))
        negative+=int(np.all(s<0))
    assert mixed==0
    autouv.save_glb(str(a.out/(name+".glb")),result.vertices,result.faces,result.uv)
    autouv.render_uv(result,str(a.out/(name+".png")))
    rows[name]={"upstream":result.stats,"audit":audit,"mixed_orientation_charts":mixed,
                "negative_orientation_charts":negative}
    # Validate actual export, not only in-memory UVs.
    r=trimesh.load_scene(a.out/(name+".glb"),process=False).to_mesh()
    assert len(r.faces)==len(faces)
    assert np.allclose(r.bounds,m.bounds,atol=1e-7,rtol=0)
    exported=uv_audit(r.visual.uv[r.faces])
    assert exported["outside"]==exported["degenerate"]==exported["overlap_pairs"]==0,exported
    rows[name]["exported_uv_audit"]=exported
assert hashlib.sha256(a.asset.read_bytes()).hexdigest()==digest
report={"source_sha256":digest,"triangles":len(faces),"exact_weld_vertices":len(vertices),
        "source_preserved":True,"geometry_only":True,"layouts":rows}
(a.out/"report.json").write_text(json.dumps(report,indent=2)+"\n")
print(json.dumps(report,indent=2))

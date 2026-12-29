"""Original trimesh section and capped-slice APIs on a real CAD receiver.

Geometry-only candidate; source shading/UV/skin data is deliberately not
transferred. Axes and lengths are in glTF world metres.
"""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
import trimesh

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("asset", type=Path)
p.add_argument("out", type=Path)
p.add_argument("--normal", nargs=3, type=float, default=[0,1,0])
p.add_argument("--fractions", nargs="+", type=float, default=[.15,.57,.91])
p.add_argument("--cut", type=float, default=.57)
p.add_argument("--engine", choices=["triangle","earcut"], default="triangle")
a = p.parse_args()
a.out.mkdir(parents=True, exist_ok=False)
assert all(0<f<1 for f in a.fractions+[a.cut])
n=np.array(a.normal,float)
assert np.isfinite(n).all() and np.linalg.norm(n)>0
n/=np.linalg.norm(n)
digest=hashlib.sha256(a.asset.read_bytes()).hexdigest()
m=trimesh.load_scene(a.asset,process=False).to_mesh()
m.visual=trimesh.visual.ColorVisuals(mesh=m)
m.merge_vertices(merge_tex=True,merge_norm=True)
assert m.is_volume and len(m.split())==1, "Use one closed consistently oriented solid"
assert np.isfinite(m.vertices).all()
lo,hi=(m.vertices@n).min(),(m.vertices@n).max()
origin=n*lo
heights=np.array(a.fractions)*(hi-lo)
sections=m.section_multiplane(plane_origin=origin,plane_normal=n,heights=heights)
rows=[]
for i,(fraction,section) in enumerate(zip(a.fractions,sections)):
    assert section is not None and section.is_closed
    polygons=section.polygons_full
    assert all(poly.is_valid and poly.area>0 for poly in polygons)
    # Upstream path exporter writes DXF; scale to millimetres explicitly.
    path_mm=section.copy()
    path_mm.apply_scale(1000.)
    path_mm.units="mm"
    dxf=a.out/f"section-{i:02d}.dxf"
    path_mm.export(str(dxf))
    dxf_reload=trimesh.load_path(str(dxf))
    assert dxf_reload.is_closed
    assert abs(dxf_reload.area-section.area*1e6)/(section.area*1e6)<1e-6
    assert dxf.stat().st_size>0
    # Preserve the exact transform from 2D metres back to original 3D.
    rows.append({"fraction":fraction,"area_mm2":float(section.area*1e6),
                 "loops":len(section.discrete),"regions":len(polygons),
                 "holes":sum(len(poly.interiors) for poly in polygons),
                 "to_3D_metres":np.asarray(section.metadata["to_3D"]).tolist(),
                 "dxf_units":"mm","file":dxf.name})
cut_origin=origin+n*(hi-lo)*a.cut
parts=[m.slice_plane(plane_origin=cut_origin,plane_normal=direction,cap=True,engine=a.engine) for direction in (n,-n)]
vsum=0
reports=[]
for i,part in enumerate(parts):
    assert part.is_volume and len(part.faces)>0, "Reject open or inverted cap"
    assert np.isfinite(part.vertices).all()
    distances=(part.vertices-cut_origin)@n
    assert distances.min()>=-1e-7 if i==0 else distances.max()<=1e-7
    assert part.area_faces.min()>1e-14, f"Degenerate or near-zero face: {part.area_faces.min():.6g} m²"
    part.visual=trimesh.visual.ColorVisuals(mesh=part)
    dst=a.out/("positive.glb" if i==0 else "negative.glb")
    part.export(dst)
    vsum+=part.volume
    # Reimport the actual candidate; no reliance on the in-memory object.
    reload=trimesh.load_scene(dst,process=False).to_mesh()
    reload.merge_vertices(merge_tex=True,merge_norm=True)
    assert reload.is_volume and reload.area_faces.min()>1e-14
    assert abs(reload.volume-part.volume)/part.volume<1e-5
    assert len(reload.faces)==len(part.faces)
    reports.append({"file":dst.name,"vertices":len(part.vertices),"triangles":len(part.faces),
                    "volume_mm3":float(part.volume*1e9),"watertight":bool(reload.is_watertight)})
error=abs(vsum-m.volume)/m.volume
assert error<1e-6,error
assert hashlib.sha256(a.asset.read_bytes()).hexdigest()==digest
report={"trimesh":trimesh.__version__,"source_sha256":digest,"source_triangles":len(m.faces),
        "source_volume_mm3":float(m.volume*1e9),"normal":n.tolist(),"sections":rows,
        "engine":a.engine,"cut_origin_m":cut_origin.tolist(),"parts":reports,"relative_volume_error":float(error),
        "source_preserved":True,"geometry_only":True}
(a.out/"report.json").write_text(json.dumps(report,indent=2)+"\n")
print(json.dumps(report,indent=2))

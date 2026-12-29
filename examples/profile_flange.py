"""Author an editable mounting flange from a measured closed DXF section.

Input coordinates must be in millimetres. The original section is a design
constraint, not replaced by a fitted circle. Compose existing planar APIs.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import numpy as np
import shapely
from shapely.geometry import Point, LineString, Polygon
from shapely.ops import unary_union
import trimesh

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from agentmesh.profiles import polygon,offset,extrude

p=argparse.ArgumentParser(description=__doc__)
p.add_argument("section",type=Path)
p.add_argument("out",type=Path)
p.add_argument("--clearance-mm",type=float,default=.25)
p.add_argument("--wall-mm",type=float,default=3.0)
p.add_argument("--bolt-circle-mm",type=float,default=29.)
p.add_argument("--lug-radius-mm",type=float,default=3.3)
p.add_argument("--hole-radius-mm",type=float,default=1.6)
p.add_argument("--slot-extension-mm",type=float,default=1.0)
p.add_argument("--depth-mm",type=float,default=2.)
p.add_argument("--min-web-mm",type=float,default=1.)
a=p.parse_args()
params={k:v for k,v in vars(a).items() if k.endswith("_mm")}
assert all(np.isfinite(x) for x in params.values())
assert all(x>0 for k,x in params.items() if k!="slot_extension_mm") and a.slot_extension_mm>=0
a.out.mkdir(parents=True,exist_ok=False)
digest=hashlib.sha256(a.section.read_bytes()).hexdigest()
path=trimesh.load_path(a.section)
assert path.is_closed and len(path.polygons_full)==1
outline=path.polygons_full[0]
assert not outline.interiors and outline.is_valid
# DXF units are explicitly supplied by the caller, never inferred.
source=polygon(np.asarray(outline.exterior.coords)*.001)
center=np.array(source.centroid.coords[0])
scale=.001
def design(slot_extension):
    aperture=offset(source,a.clearance_mm*scale)
    outer=offset(aperture,a.wall_mm*scale)
    assert aperture.geom_type==outer.geom_type=="Polygon"
    anchors=[center+np.asarray(d)*a.bolt_circle_mm*.5*scale for d in ((1,0),(0,1),(-1,0),(0,-1))]
    lugs=[Point(x).buffer(a.lug_radius_mm*scale,quad_segs=16) for x in anchors]
    envelope=unary_union([outer,*lugs])
    if envelope.geom_type!="Polygon" or not envelope.is_valid or envelope.interiors:
        raise ValueError("Mounting lugs must form a single continuous outer region")
    holes=[]
    for i,xy in enumerate(anchors):
        # Two opposite mounting holes may become tangential adjustment slots.
        delta=np.array([0,slot_extension*.5*scale])
        if i%2==0 and slot_extension>0:
            hole=LineString([xy-delta,xy+delta]).buffer(a.hole_radius_mm*scale,quad_segs=16)
        else:
            hole=Point(xy).buffer(a.hole_radius_mm*scale,quad_segs=16)
        holes.append(hole)
    cutters=[aperture,*holes]
    webs=[c.distance(envelope.exterior) for c in cutters]
    for i,c in enumerate(cutters):
        for d in cutters[:i]:webs.append(c.distance(d))
    if any(not envelope.contains(c) for c in cutters) or min(webs)<a.min_web_mm*scale-1e-9:
        raise ValueError("Cutout escapes envelope or violates minimum web")
    region=envelope.difference(unary_union(cutters))
    assert region.geom_type=="Polygon" and region.is_valid and len(region.interiors)==5
    # Check actual Boolean result, not just nominal dimensions.
    assert abs(region.area-(envelope.area-sum(c.area for c in cutters)))<1e-12
    assert region.intersection(aperture).area<1e-14
    return region,min(webs),aperture
def export_variant(name,slot_extension):
    region,web,aperture=design(slot_extension)
    folder=a.out/name
    folder.mkdir()
    # Keep the exact profile as an existing am.py profile specification.
    spec={"outer_m":list(region.exterior.coords),"holes_m":[list(r.coords) for r in region.interiors],"depth_m":a.depth_mm*scale}
    (folder/"profile.json").write_text(json.dumps(spec,indent=2)+"\n")
    # Original AgentMesh extrusion calls Shapely's constrained Delaunay.
    solid=extrude(region,a.depth_mm*scale)
    m=trimesh.Trimesh(vertices=solid["vertices"],faces=solid["faces"],process=False)
    assert m.is_volume and len(m.split())==1 and m.area_faces.min()>1e-14
    # Audit cap coverage independently against the 2D design.
    top=m.vertices[:,2].max()
    cap=m.triangles[np.all(np.isclose(m.triangles[:,:,2],top,atol=1e-10,rtol=0),axis=1)]
    caps=[Polygon(t[:,:2]) for t in cap]
    cap_union=unary_union(caps)
    assert cap_union.symmetric_difference(region).area<1e-12
    assert abs(sum(t.area for t in caps)-region.area)<1e-12
    # Export a metric cut pattern, with every aperture retained.
    points=[];entities=[]
    for ring in [region.exterior,*region.interiors]:
        coords=np.asarray(ring.coords)[:-1]*1000
        start=len(points);points.extend(coords)
        entities.append(trimesh.path.entities.Line(np.r_[np.arange(start,len(points)),start]))
    cut=trimesh.path.Path2D(entities=entities,vertices=points)
    cut.units="mm"
    cut.export(str(folder/"cut-pattern.dxf"))
    reread=trimesh.load_path(folder/"cut-pattern.dxf")
    assert reread.is_closed and len(reread.polygons_full)==1
    dxf=reread.polygons_full[0]
    assert len(dxf.interiors)==5
    assert abs(dxf.area-region.area*1e6)<1e-5
    m.export(folder/"flange.glb")
    reload=trimesh.load_scene(folder/"flange.glb",process=False).to_mesh()
    reload.merge_vertices(merge_tex=True,merge_norm=True)
    assert reload.is_volume and len(reload.faces)==len(m.faces)
    assert abs(reload.volume-m.volume)/m.volume<1e-6
    section=reload.section(plane_origin=[0,0,0],plane_normal=[0,0,1])
    planar,_=section.to_2D()
    assert len(planar.polygons_full)==1 and len(planar.polygons_full[0].interiors)==5
    assert abs(planar.area-region.area)/region.area<1e-6
    return {"slot_extension_mm":slot_extension,"holes":len(region.interiors),
        "area_mm2":region.area*1e6,"aperture_area_mm2":aperture.area*1e6,
        "minimum_web_mm":web*1000,"volume_mm3":float(m.volume*1e9),
        "triangles":len(m.faces),"dxf_area_mm2":float(dxf.area),
        "cap_symmetric_difference_mm2":cap_union.symmetric_difference(region).area*1e6,
        "reimported_section_area_mm2":float(planar.area*1e6)}
round_variant=export_variant("round",0.)
slotted=export_variant("slotted",a.slot_extension_mm)
if a.slot_extension_mm>0:assert slotted["area_mm2"]<round_variant["area_mm2"]
assert hashlib.sha256(a.section.read_bytes()).hexdigest()==digest
report={"source_sha256":digest,"source_area_mm2":source.area*1e6,"shapely":shapely.__version__,"geos":shapely.geos_version_string,
        "trimesh":trimesh.__version__,"parameters":params,"round":round_variant,"slotted":slotted,
        "source_preserved":True,"geometry_only":True}
(a.out/"report.json").write_text(json.dumps(report,indent=2)+"\n")
print(json.dumps(report,indent=2))

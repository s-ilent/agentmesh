"""Host-side validation (run outside Blender with Shapely 2.1+)."""
import json, struct
from pathlib import Path
from shapely.geometry import Polygon, box
from shapely.strtree import STRtree

def footprint_clearance(a,b,minimum):
    """Polygon footprints in metres; touching counts as intersection."""
    a,b=Polygon(a),Polygon(b)
    if not a.is_valid or not b.is_valid or a.is_empty or b.is_empty:
        raise ValueError("Invalid footprint")
    distance=a.distance(b)
    return dict(intersects=a.intersects(b),clearance_m=distance,
                accepted=not a.intersects(b) and distance>=minimum)

def uv_audit(tris,tolerance=1e-10):
    polys=[Polygon(t) for t in tris]
    tree=STRtree(polys)
    pairs=tree.query(polys,predicate='intersects')
    overlaps=[]
    for i,j in zip(*pairs):
        if i>=j: continue
        area=polys[i].intersection(polys[j]).area
        if area>tolerance: overlaps.append(area)
    atlas=box(0,0,1,1)
    return dict(triangles=len(tris),overlap_pairs=len(overlaps),
                overlap_area=sum(overlaps),degenerate=sum(p.area<1e-12 for p in polys),
                outside=sum(not atlas.covers(p) for p in polys),
                occupancy=sum(p.area for p in polys))

def glb_structure(path):
    data=Path(path).read_bytes()
    magic,version,length=struct.unpack_from("<4sII",data,0)
    if magic!=b"glTF" or version!=2 or length!=len(data):
        raise ValueError("Invalid GLB header")
    n,kind=struct.unpack_from("<I4s",data,12)
    if kind!=b"JSON": raise ValueError("Missing JSON chunk")
    doc=json.loads(data[20:20+n])
    prims=[p for mesh in doc["meshes"] for p in mesh["primitives"]]
    attrs=[sorted(p["attributes"]) for p in prims]
    triangles=sum(doc["accessors"][p["indices"]]["count"]//3 for p in prims)
    return dict(triangles=triangles,primitives=len(prims),materials=len(doc.get("materials",[])),
                images=len(doc.get("images",[])),attributes=attrs,
                texture_coordinates=[dict(normal=m.get("normalTexture",{}).get("texCoord",0),
                   albedo=m.get("pbrMetallicRoughness",{}).get("baseColorTexture",{}).get("texCoord",0))
                   for m in doc.get("materials",[])])

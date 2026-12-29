"""Headless Homemaker topology bridge (pinned external GPL-3.0-or-later tool).

No residential element population: The authored semantic cell graph and shared
faces are extracted from actual Molior/Topologic topology for its own IFC style.
"""
import json, subprocess, sys
from pathlib import Path

PIN = "3b7caafb02889f6e2311c865fa75633f97a946ba"

def main(source, destination, homemaker):
    homemaker = Path(homemaker).resolve()
    # Setuptools-style extracted archive from the verified specialist installer,
    # or a clean pinned Git checkout. Validate every extracted upstream file.
    if (homemaker/".git").exists():
        revision = subprocess.check_output(["git", "-C", str(homemaker), "rev-parse", "HEAD"], text=True).strip()
        if revision != PIN:
            raise RuntimeError(f"Homemaker revision {revision}, expected {PIN}")
        if subprocess.check_output(["git","-C",str(homemaker),"status","--porcelain","--untracked-files=no"],text=True).strip():
            raise RuntimeError("Homemaker checkout has modified tracked files")
    else:
        import hashlib
        sha=lambda data: hashlib.sha256(data).hexdigest()
        sources=json.loads((Path(__file__).resolve().parents[1]/"sources.json").read_text())
        record=next(r for r in sources if r["group"]=="bim")
        entries=[[p.relative_to(homemaker).as_posix(),sha(p.read_bytes())]
                 for p in sorted(homemaker.rglob("*")) if p.is_file()
                 and "__pycache__" not in p.parts]
        entries.sort()
        if sha(json.dumps(entries,separators=(",",":")).encode())!=record["tree"]:
            raise RuntimeError("Homemaker source tree does not match pinned archive")
    sys.path.insert(0, str(homemaker))
    from molior.rooms import document_to_faces_and_widgets
    from molior import Molior
    from topologic_core import CellUtility, Vertex, FaceUtility
    from shapely.geometry import Polygon
    from shapely.ops import unary_union

    doc = json.loads(Path(source).read_text())
    faces, widgets = document_to_faces_and_widgets(doc)
    builder = Molior.from_faces_and_widgets(
        faces=faces, widgets=widgets, name=doc["name"],
        share_dir=str(homemaker/"share"))
    topology = builder.cellcomplex
    if topology is None:
        raise ValueError("Homemaker produced no closed CellComplex")
    cells = []
    topology.Cells(None, cells)
    if len(cells) != len(doc["rooms"]):
        raise ValueError(f"Homemaker closed {len(cells)} cells; expected {len(doc['rooms'])}")
    resolved = []
    used = set()
    for room in doc["rooms"]:
        p = Polygon(room["vertices"])
        point = p.representative_point()
        z = room["elevation"]
        q = Vertex.ByCoordinates(point.x, point.y, z + room["height"]/2)
        matches = [(i,c) for i,c in enumerate(cells) if int(CellUtility.Contains(c,q,0.0001)) == 0]
        if len(matches) != 1 or matches[0][0] in used:
            raise ValueError(f"{room['name']}: not a unique interior cell ({len(matches)})")
        i, c = matches[0]
        used.add(i)
        volume = CellUtility.Volume(c)
        if abs(volume-p.area*room["height"]) > 0.002:
            raise ValueError(f"{room['name']}: actual volume {volume} not {p.area*room['height']}")
        fs=[]; c.Faces(None,fs)
        floor=[]
        for face in fs:
            vs=[]; face.ExternalBoundary().Vertices(None,vs)
            coords=[(v.X(),v.Y(),v.Z()) for v in vs]
            if coords and all(abs(v[2]-z)<0.0001 for v in coords):
                floor.append(Polygon([(v[0],v[1]) for v in coords]))
        actual=unary_union(floor)
        if actual.symmetric_difference(p).area > 0.001:
            raise ValueError(f"{room['name']}: actual floor partition differs by {actual.symmetric_difference(p).area:g} m²")
        resolved.append(dict(room, index=i, volume_m3=volume,
                             vertices=list(actual.exterior.coords)[:-1]))
    name_by_index={r["index"]:r["name"] for r in resolved}
    shared=[]
    all_faces=[];topology.Faces(None,all_faces)
    for face in all_faces:
        owners=[];face.Cells(topology,owners)
        if len(owners)>2:
            raise ValueError("non-manifold semantic cell face")
        if len(owners)!=2:
            continue
        ids=[]
        for owner in owners:
            ids.append(next(i for i,c in enumerate(cells) if c.IsSame(owner)))
        verts=[];face.ExternalBoundary().Vertices(None,verts)
        shared.append({"rooms":[name_by_index[i] for i in ids],
                       "vertices":[[v.X(),v.Y(),v.Z()] for v in verts],
                       "area_m2":FaceUtility.Area(face)})
    Path(destination).write_text(json.dumps({"homemaker":PIN,"cells":resolved,
                                            "shared_faces":shared},indent=2)+"\n")
    print(f"Homemaker resolved {len(cells)} closed semantic cells, {len(shared)} shared faces")
if __name__=="__main__":
    main(*sys.argv[1:])


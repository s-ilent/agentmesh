"""Plan visual services on the actual flat BIM receiver; do not alter the IFC.

Usage: python specialists/bim/visual_services.py RECIPE BUILD CONFIG OUTPUT
The general agentmesh.visual_fitout planner also accepts project-supplied
surfaces, anchors and clearance prisms independently of this BIM adapter.
"""
import argparse
import json
from pathlib import Path
import sys
import numpy as np
from shapely.geometry import Polygon, box, LineString
from shapely.geometry.polygon import orient
from shapely.affinity import scale

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from agentmesh.visual_fitout import Surface, measured_region, expand_rules, plan


def frame(origin, u, v):
    m = np.eye(4)
    m[:3, :3] = np.stack((u, v, np.cross(u, v)), axis=1)
    m[:3, 3] = origin
    return m


def triangles(records, material):
    rows = [np.asarray(r["vertices"])[np.asarray(r["faces"], dtype=int)]
            for r in records if r["kind"] == "finish" and r["material"] == material]
    return np.concatenate(rows) if rows else np.empty((0, 3, 3))


def surfaces_from_build(recipe, topology, records):
    """Use real finish triangles, not nominal rectangles covering openings.

    This adapter handles the existing flat single-storey default finish.
    Other wall or ceiling systems should provide their own measured frames
    rather than silently infer a mount on an unverified plane.
    """
    if "levels" in recipe:
        raise ValueError("Supply measured per-level surfaces for multilevel recipes")
    z = float(recipe.get("elevation", 0))
    h = float(recipe["clear_height"])
    t = float(recipe["wall_thickness"])
    rooms = {r["name"]: r for r in recipe["rooms"] if not r.get("outdoor")}
    wall = triangles(records, "Wall")
    ceiling = triangles(records, "Ceiling")
    surfaces = []
    for row in sorted(topology["cells"], key=lambda r: r["name"]):
        name = row["name"]
        if name not in rooms:
            continue
        clear = Polygon(row["vertices"]).buffer(-t/2, join_style="mitre")
        if clear.is_empty or clear.geom_type != "Polygon":
            raise ValueError("Unsupported flat room inset: "+name)
        ring = list(orient(clear, sign=1).exterior.coords)[:-1]
        start = min(range(len(ring)), key=lambda i: tuple(round(v, 7) for v in ring[i]))
        ring = ring[start:]+ring[:start]
        for i, (a, b) in enumerate(zip(ring, ring[1:]+ring[:1])):
            length = np.linalg.norm(np.asarray(a)-b)
            u = (np.asarray(a)-b)/length
            m = frame((*b, z), (*u, 0.), (0., 0., 1.))
            region = measured_region(wall, m, box(0, 0, length, h))
            if region.area > 1e-6:
                surfaces.append(Surface(f"{name}/wall/{i}", name, "wall", m, region))
        m = frame((0., 0., z+h), (1., 0., 0.), (0., -1., 0.))
        region = measured_region(ceiling, m, scale(clear, yfact=-1, origin=(0, 0)))
        if region.area > 1e-6:
            surfaces.append(Surface(f"{name}/ceiling", name, "ceiling", m, region))
    return surfaces


def entrances(recipe, surfaces):
    """One anchor per real doorway side; prioritize its own adjacent wall.

    The fixture radius determines which jamb is preferred. Latch-side or
    primary-entrance intent can be authored as a replacement semantic anchor.
    """
    z = float(recipe.get("elevation", 0))
    anchors = []
    for opening in recipe.get("apertures", []):
        if opening.get("sill", 0) != 0:
            continue
        segment = LineString(opening["segment"])
        midpoint = segment.interpolate(.5, normalized=True)
        for room in opening["rooms"]:
            if room == "exterior":
                continue
            eligible = []
            a, b = np.asarray(opening["segment"])
            tangent = (b-a)/segment.length
            for s in surfaces:
                if s.room != room or s.kind != "wall":
                    continue
                if abs(np.dot(s.frame[:2, 0], tangent)) < .99999:
                    continue
                u, _, n = s.project((midpoint.x, midpoint.y, z))
                if abs(n) > recipe["wall_thickness"]/2+.001:
                    continue
                if s.region.bounds[0] <= u <= s.region.bounds[2]:
                    eligible.append((abs(n), s.id))
            if eligible:
                anchors.append(dict(id=f"{room}/entrance/{opening['name']}",
                                    room=room, tags=["entrance"],
                                    point=[midpoint.x, midpoint.y, z],
                                    surface=min(eligible)[1]))
    return anchors


def generate(recipe, topology, records, config):
    surfaces = surfaces_from_build(recipe, topology, records)
    anchors = entrances(recipe, surfaces)+config.get("anchors", [])
    obstacles = [dict(footprint=Polygon(o["footprint"]), z_interval=o["z_interval"],
                      margin=o.get("margin", 0.)) for o in config.get("obstacles", [])]
    requests = expand_rules(surfaces, anchors, config["rules"])
    result = plan(surfaces, config["assets"], requests, obstacles,
                  locks=config.get("locks"), excluded=config.get("excluded", []))
    result["surfaces"] = [dict(id=s.id, room=s.room, kind=s.kind,
                               frame=s.frame.tolist(), area_m2=s.region.area)
                          for s in surfaces]
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("recipe", "build", "config", "output"):
        p.add_argument(name, type=Path)
    a = p.parse_args()
    def read(path):
        return json.loads(path.read_text())
    if read(a.build/"validation.json").get("status") != "passed":
        raise ValueError("Expected validated single-storey BIM build")
    result = generate(read(a.recipe), read(a.build/"topology.json"),
                      read(a.build/"meshes.json"), read(a.config))
    if a.output.resolve() in {a.recipe.resolve(), a.config.resolve(),
                               *((a.build/n).resolve() for n in ("validation.json", "topology.json", "meshes.json"))}:
        raise ValueError("Do not overwrite BIM inputs")
    a.output.parent.mkdir(parents=True, exist_ok=True)
    a.output.write_text(json.dumps(result, indent=2)+"\n")
    print(f"Planned {len(result['placements'])} visual fixtures; omitted {len(result['skipped'])}")


if __name__ == "__main__":
    main()

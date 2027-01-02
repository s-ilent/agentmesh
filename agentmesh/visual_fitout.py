"""Deterministic visual fitout planning on measured planar mounting surfaces.

The planner places authored asset envelopes, not engineering systems. It does
not infer wiring, connections, pipe sizing, coverage certification or hidden
geometry. All coordinates are metres; mount-local +Z faces into the room.
"""
from dataclasses import dataclass
from math import ceil
import numpy as np
from shapely.geometry import Polygon, Point, box
from shapely.ops import unary_union
from agentmesh.spatial import rigid, snap, footprint, clearance


@dataclass(frozen=True)
class Surface:
    id: str
    room: str
    kind: str
    frame: object
    region: object

    def __post_init__(self):
        m = rigid(self.frame)
        if self.kind == "wall":
            if not np.allclose(m[:3, 1], [0, 0, 1], atol=1e-8):
                raise ValueError("Wall local Y must be world up")
        elif self.kind == "ceiling":
            if not np.allclose(m[:3, 2], [0, 0, -1], atol=1e-8):
                raise ValueError("Ceiling normal must point down")
        else:
            raise ValueError("Unsupported mount kind")
        if (not self.id or not self.room or self.region.is_empty or
                not self.region.is_valid or self.region.geom_type not in ("Polygon", "MultiPolygon")):
            raise ValueError("Invalid mounting region")
        object.__setattr__(self, "frame", m)

    def project(self, point):
        return self.frame[:3, :3].T @ (np.asarray(point) - self.frame[:3, 3])

    def world(self, u, v, n=0.):
        return self.frame[:3, :3] @ [u, v, n] + self.frame[:3, 3]


def measured_region(triangles, frame, clip, *, tolerance=2e-6):
    """Union actual front-facing coplanar triangles, preserving aperture holes.

    Clip is the owning room's surface-local extent. Nonplanar and rear-facing
    triangles are ignored, not projected through a wall or onto glazing.
    """
    m = rigid(frame)
    t = np.asarray(triangles, dtype=float).reshape(-1, 3, 3)
    if not np.isfinite(t).all() or not 0 < tolerance <= .001:
        raise ValueError("Invalid mounting triangles")
    local = (t - m[:3, 3]) @ m[:3, :3]
    n = np.cross(local[:, 1] - local[:, 0], local[:, 2] - local[:, 0])
    good = (np.max(abs(local[:, :, 2]), axis=1) <= tolerance) & (n[:, 2] > 1e-12)
    return unary_union([Polygon(q[:, :2]) for q in local[good]]).intersection(clip)


def _asset(spec):
    w, h, d = map(float, spec["size"])
    edge = float(spec.get("edge_clearance", .02))
    gap = float(spec.get("gap", .001))
    separation = float(spec.get("separation", .015))
    if (not np.isfinite([w, h, d, edge, gap, separation]).all() or
            min(w, h, d) <= 0 or min(edge, gap, separation) < 0):
        raise ValueError("Invalid fixture envelope")
    return w, h, d, edge, gap, separation


def _envelope(surface, uv, spec):
    w, h, d, edge, gap, separation = _asset(spec)
    u, v = uv
    patch = box(u-w/2-edge, v-h/2-edge, u+w/2+edge, v+h/2+edge)
    if not surface.region.covers(patch):
        return None
    points = np.array([surface.world(x, y, z)
                       for x in (u-w/2, u+w/2)
                       for y in (v-h/2, v+h/2)
                       for z in (gap, gap+d)])
    volume = dict(footprint=footprint(points), z_interval=(float(points[:, 2].min()),
                                                          float(points[:, 2].max())),
                  margin=separation)
    frame = surface.frame.copy()
    frame[:3, 3] = surface.world(u, v, gap)
    matrix = snap(spec.get("socket", np.eye(4)), frame)
    return volume, matrix


def _conflict(volume, other):
    return not clearance(volume["footprint"], volume["z_interval"],
                         other["footprint"], other["z_interval"],
                         margin=max(volume["margin"], other.get("margin", 0.)))["passes"]


def _candidates(request, surfaces, asset):
    """Finite, ranked search near the semantic target. No random scatter."""
    target = np.asarray(request["point"], dtype=float)
    radius = float(request.get("radius", 1.5))
    step = float(request.get("step", .10))
    if (target.shape != (3,) or not np.isfinite(target).all() or
            not np.isfinite([radius, step]).all() or radius <= 0 or step <= 0 or radius/step > 50):
        raise ValueError("Invalid placement search")
    n = ceil(radius/step)
    offsets = [0.] + [k*step*sign for k in range(1, n+1) for sign in (-1, 1)]
    ranked = []
    for s in surfaces:
        if s.room != request["room"] or s.kind != asset["mount"]:
            continue
        if request.get("surface") not in (None, s.id):
            continue
        u, v, _ = s.project(target)
        vertical = offsets if s.kind == "ceiling" else [0.]
        for dx in offsets:
            for dy in vertical:
                uv = (float(u+dx), float(v+dy))
                distance = float(np.linalg.norm(s.world(*uv)-target))
                if distance <= radius+1e-9:
                    ranked.append((distance, s.id, uv, s))
    ranked.sort(key=lambda r: (round(r[0], 9), r[1], r[2]))
    return [(s, uv) for _, _, uv, s in ranked]


def expand_rules(surfaces, anchors, rules):
    """Expand semantic anchors or regular ceiling grids into stable requests.

    Anchors represent useful clusters (a workstation bank, entrance, counter),
    not individual electronic devices. Rules may cap successful placements per
    room. Grid positions are aesthetic spacing hints, never coverage claims.
    """
    anchors, rules = list(anchors), list(rules)
    if (len({a["id"] for a in anchors}) != len(anchors) or
            len({r["id"] for r in rules}) != len(rules)):
        raise ValueError("Duplicate anchor or rule ID")
    requests = []
    for rule in sorted(rules, key=lambda q: q["id"]):
        target = rule["target"]
        selected = [a for a in anchors if target in a.get("tags", [])]
        if target == "ceiling_grid":
            spacing = float(rule["spacing"])
            if not np.isfinite(spacing) or spacing <= 0:
                raise ValueError("Invalid visual grid spacing")
            selected = []
            for s in sorted(surfaces, key=lambda q: q.id):
                if s.kind != "ceiling":
                    continue
                x, y, X, Y = s.region.bounds
                nx, ny = max(1, ceil((X-x)/spacing)), max(1, ceil((Y-y)/spacing))
                if nx*ny > 10000:
                    raise ValueError("Visual grid exceeds candidate budget")
                for i in range(nx):
                    for j in range(ny):
                        cell = s.region.intersection(box(x+(X-x)*i/nx, y+(Y-y)*j/ny,
                                                        x+(X-x)*(i+1)/nx, y+(Y-y)*(j+1)/ny))
                        if cell.area < 1e-7:
                            continue
                        q = cell.centroid
                        if not cell.covers(q):
                            q = cell.representative_point()
                        selected.append(dict(id=f"{s.id}/{i}/{j}", room=s.room,
                                             surface=s.id, point=s.world(q.x, q.y)))
        for a in sorted(selected, key=lambda q: q["id"]):
            if "rooms" in rule and a["room"] not in rule["rooms"]:
                continue
            point = np.asarray(a["point"], dtype=float).copy()
            point[2] += float(rule.get("height_offset", 0.))
            requests.append(dict(id=rule["id"]+"/"+a["id"], rule=rule["id"],
                                 asset=rule["asset"], room=a["room"], point=point.tolist(),
                                 surface=a.get("surface"), priority=rule.get("priority", 0),
                                 radius=rule.get("radius", 1.5), step=rule.get("step", .10),
                                 max_per_room=rule.get("max_per_room")))
    return requests


def plan(surfaces, assets, requests, obstacles=(), *, locks=None, excluded=()):
    """Resolve fixture poses and report omitted requests.

    Explicit locks are tried first but never bypass physical fit. A conflicting
    lock stays unresolved, rather than silently moving the artist's fixture.
    Greedy priority ordering is intentional: no global optimality guarantee.
    """
    surfaces = list(surfaces)
    by_id = {s.id: s for s in surfaces}
    requests = list(requests)
    ids = {q["id"] for q in requests}
    if len(by_id) != len(surfaces) or len(ids) != len(requests):
        raise ValueError("Duplicate surface or request ID")
    locks = locks or {}
    excluded = set(excluded)
    if (set(locks) | excluded) - ids or set(locks) & excluded:
        raise ValueError("Unknown or contradictory placement override")
    for asset in assets.values():
        _asset(asset)
        rigid(asset.get("socket", np.eye(4)))
        if asset["mount"] not in ("wall", "ceiling"):
            raise ValueError("Unsupported asset mount")
    occupied = list(obstacles)
    for o in occupied:
        g = o["footprint"]
        if g.is_empty or not g.is_valid or g.area <= 0:
            raise ValueError("Invalid obstacle footprint")
        # Reuse the host prism validator, including interval and margin checks.
        clearance(g, o["z_interval"], g, o["z_interval"], margin=o.get("margin", 0.))
    placed, skipped, counts = [], [], {}
    for r in sorted(requests, key=lambda q: (q["id"] not in locks, -q.get("priority", 0), q["id"])):
        key = r["id"]
        a = assets[r["asset"]]
        group = (r.get("rule", key), r["room"])
        cap = r.get("max_per_room")
        if cap is not None and (type(cap) is not int or cap < 0):
            raise ValueError("Invalid room fixture budget")
        def skip(reason):
            skipped.append(dict(id=key, asset=r["asset"], room=r["room"], reason=reason))
        if key in excluded:
            skip("excluded")
            continue
        if key not in locks and cap is not None and counts.get(group, 0) >= cap:
            skip("room budget")
            continue
        if key in locks:
            lock = locks[key]
            s = by_id.get(lock["surface"])
            uv = tuple(map(float, lock["uv"]))
            if (s is None or s.room != r["room"] or s.kind != a["mount"] or
                    len(uv) != 2 or not np.isfinite(uv).all()):
                skip("invalid lock")
                continue
            candidates = [(s, uv)]
        else:
            candidates = _candidates(r, surfaces, a)
        for s, uv in candidates:
            result = _envelope(s, uv, a)
            if result is None:
                continue
            volume, matrix = result
            if any(_conflict(volume, o) for o in occupied):
                continue
            occupied.append(volume)
            placed.append(dict(id=key, asset=r["asset"], room=r["room"],
                               surface=s.id, uv=list(uv), matrix=matrix.tolist(),
                               locked=key in locks))
            counts[group] = counts.get(group, 0)+1
            break
        else:
            skip("locked pose obstructed" if key in locks else "no clear mounting candidate")
    return dict(placements=sorted(placed, key=lambda q: q["id"]),
                skipped=sorted(skipped, key=lambda q: q["id"]))

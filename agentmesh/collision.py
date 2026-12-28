"""Collision decomposition for extruded planar footprints.

Prismatic decomposition is exact in XY and Z, with deterministic greedy
convex merging of the constrained triangulation. Not general mesh CoACD.
"""
import numpy as np
from shapely import constrained_delaunay_triangles
from shapely.ops import unary_union
from .profiles import extrude

def prism_decompose(region,depth_m,*,z_m=0.,max_vertices=16):
    if region.geom_type!="Polygon" or not region.is_valid or region.is_empty:
        raise ValueError("Expected valid single polygon")
    if not np.isfinite(depth_m+z_m) or depth_m<=0 or type(max_vertices) is not int or max_vertices<3:
        raise ValueError("Invalid prism parameters")
    tol=max(1e-14,region.area*1e-10)
    def order(p):return (tuple(p.bounds),p.wkb_hex)
    parts=sorted(constrained_delaunay_triangles(region).geoms,key=order)
    initial=len(parts)
    while True:
        candidates=[]
        for i,a in enumerate(parts):
            for j in range(i+1,len(parts)):
                b=parts[j]
                if a.boundary.intersection(b.boundary).length<=1e-12:continue
                u=a.union(b)
                if u.geom_type!="Polygon" or u.interiors:continue
                hull=u.convex_hull
                if hull.difference(u).area>tol:continue
                # Preserve exact union, including collinear vertices, rather
                # than using a slightly larger hull.
                if not hull.equals(u):continue
                q=u.simplify(0,preserve_topology=True)
                if not q.equals(u) or len(q.exterior.coords)-1>max_vertices:continue
                candidates.append((-(a.length+b.length-u.length),i,j,q))
        if not candidates:break
        _,i,j,q=min(candidates,key=lambda a:a[:3])
        parts=sorted([p for k,p in enumerate(parts) if k not in (i,j)]+[q],key=order)
    if any(not p.equals(p.convex_hull) for p in parts):raise ValueError("Nonconvex piece")
    union=unary_union(parts)
    if region.symmetric_difference(union).area>tol or abs(sum(p.area for p in parts)-region.area)>tol:
        raise ValueError("Decomposition changed source footprint")
    pieces=[extrude(p,depth_m,z_m=z_m) for p in parts]
    expected=region.area*depth_m
    if abs(sum(p["volume_m3"] for p in pieces)-expected)>max(1e-12,expected*1e-8):
        raise ValueError("Decomposition volume mismatch")
    return dict(pieces=pieces,initial_triangles=initial,piece_count=len(pieces),
                original_volume_m3=expected,union_error_m2=float(region.symmetric_difference(union).area),
                overlap_area_m2=max(0.,float(sum(p.area for p in parts)-union.area)))

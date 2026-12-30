"""Exact room subdivision and mitred low partition panel schedules."""
import math
import shapely as sh
from shapely.geometry import Polygon,LineString,Point,box
from shapely.ops import split
from agentmesh.service_plan import strip,route_frame,local_rect

GRID=1e-7
def union(gs):return sh.union_all(list(gs),grid_size=GRID)
def diff(a,b):return sh.difference(a,b,grid_size=GRID)

def split_room(parent,segment,seed,min_area=2.,min_width=1.20):
    """Split a simple cell along one boundary-to-boundary straight chord.

    Seed identifies the first child. The receiver does not silently drop
    residual faces, create tiny rooms, or extend an incomplete chord.
    """
    if not parent.is_valid or parent.is_empty or parent.interiors:
        raise ValueError("Invalid parent room")
    if len(segment)!=2 or any(len(p)!=2 or not all(math.isfinite(v) for v in p) for p in segment):
        raise ValueError("Invalid subdivision chord")
    line=sh.set_precision(LineString(segment),GRID)
    if line.length<1.2 or any(parent.boundary.distance(Point(p))>1e-6 for p in line.coords):
        raise ValueError("Subdivision must join room boundary endpoints")
    if not parent.buffer(1e-7).covers(line) or line.intersection(parent.boundary).length>1e-6:
        raise ValueError("Subdivision crosses room exterior or follows wall")
    parts=[sh.set_precision(p,GRID) for p in split(parent,line).geoms]
    if len(parts)!=2 or any(p.geom_type!="Polygon" or not p.is_valid or p.interiors or
                           p.area<min_area or p.buffer(-min_width/2).is_empty for p in parts):
        raise ValueError("Subdivision must create two usable simple rooms")
    if union(parts).symmetric_difference(parent).area>1e-6 or parts[0].intersection(parts[1]).area>1e-7:
        raise ValueError("Subdivision does not preserve parent footprint")
    point=Point(seed)
    owners=[p for p in parts if p.contains(point)]
    if len(owners)!=1:raise ValueError("Subdivision seed must be strictly inside first child")
    return owners[0],next(p for p in parts if p is not owners[0])

def screen_layout(points,thickness=.075,pitch=1.15,post_width=.045):
    """Mitred full-width panel footprint with disjoint frame and infill."""
    if not all(math.isfinite(v) for v in (thickness,pitch,post_width)) or not (
        .045<=thickness<=.15 and .35<=pitch<=1.8 and .025<=post_width<=.10):
        raise ValueError("Invalid screen dimensions")
    pts,tangents,_=route_frame(points)
    outer=strip(pts,thickness)
    posts=[]
    for i,p in enumerate(pts):
        # At corners the square post is cut to the solved mitre envelope.
        posts.append(Point(p).buffer(post_width*.5,cap_style="square"))
    for a,b,(u,v) in zip(pts,pts[1:],tangents):
        length=math.dist(a,b);n=max(1,math.ceil(length/pitch))
        for i in range(1,n):
            x,y=a[0]+u*length*i/n,a[1]+v*length*i/n
            posts.append(local_rect((x,y,u,v),(-post_width/2,-thickness/2,post_width/2,thickness/2)))
    frame=sh.intersection(outer,union(posts),grid_size=GRID)
    field=diff(outer,frame)
    if frame.area<1e-6 or field.area<1e-6:raise ValueError("Screen has no usable panel field")
    return outer,frame,field

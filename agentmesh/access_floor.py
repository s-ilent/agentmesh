"""Metric access-floor panels, sealed joints and pedestal positions."""
from shapely.geometry import box, Point
from agentmesh.suspended_ceiling import nominal_courses, union, diff, clip

def plan(zone,pitch,holes):
    if not .45<=pitch<=.75:raise ValueError("Access floor pitch must be .45–.75 m")
    x,y,X,Y=zone.bounds
    us=nominal_courses(x,X,pitch);vs=nominal_courses(y,Y,pitch)
    tiles={}
    for i,(a,A) in enumerate(zip(us,us[1:])):
        for j,(b,B) in enumerate(zip(vs,vs[1:])):
            g=diff(clip(zone,box(a+.001,b+.001,A-.001,B-.001)),holes)
            if g.area>1e-5:tiles[i,j]=g
    seams=diff(zone,union([*tiles.values(),holes]))
    stations=[]
    for a in us:
        for b in vs:
            p=Point(min(max(a,x+.05),X-.05),min(max(b,y+.05),Y-.05))
            if zone.covers(p.buffer(.045)) and not holes.buffer(.055).intersects(p):
                stations.append(p)
    # Irregular edge pieces must have at least one local bearing position.
    for tile in tiles.values():
        if not any(tile.distance(p)<.075 for p in stations):
            p=tile.representative_point()
            if not zone.covers(p.buffer(.045)) or holes.buffer(.055).intersects(p):
                raise ValueError("Access floor perimeter piece cannot seat on pedestal")
            stations.append(p)
    return tiles,seams,stations

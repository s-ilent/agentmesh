"""Continuous board soffits with fitted cutouts and concealed support courses."""
import math
from shapely.geometry import Point, box
from agentmesh.suspended_ceiling import nominal_courses, union, diff, clip

def plan(inner,pitch,holes):
    if not .3<=pitch<=.8:raise ValueError("Invalid furring pitch")
    x,y,X,Y=inner.bounds
    xs=nominal_courses(x,X,pitch)
    support=union([inner.difference(inner.buffer(-.025,join_style="mitre")),
                   *(box(a-.018,y,a+.018,Y) for a in xs[1:-1])])
    rails=diff(clip(inner,support),holes.buffer(.025))
    stations=[]
    for a in xs[1:-1]:
        n=max(1,math.ceil((Y-y)/1.0))
        for j in range(n):
            p=Point(a,y+(j+.5)*(Y-y)/n)
            if rails.covers(p.buffer(.007)):stations.append(p)
    return diff(inner,holes),rails,stations

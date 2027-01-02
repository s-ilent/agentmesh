"""Metric suspended ceiling courses, fitted T rails and linear baffles."""
import math
import shapely as sh
from shapely.geometry import box, Point

def union(items):
    return sh.union_all(list(items),grid_size=1e-7)

def diff(a,b):
    return sh.difference(a,b,grid_size=1e-7)

def clip(a,b):
    return sh.intersection(a,b,grid_size=1e-7)

def nominal_courses(a,b,pitch):
    """Centred standard modules, with two balanced cut borders."""
    length=b-a
    if length<=pitch+1e-8:return [a,b]
    full=round(length/pitch)
    if abs(length-full*pitch)<1e-8:return [a,*[a+i*pitch for i in range(1,full)],b]
    n=max(0,math.floor(length/pitch)-1)
    edge=(length-n*pitch)/2
    return [a,*[a+edge+i*pitch for i in range(n+1)],b]

def grid_plan(inner,pitch,width,holes,penetrations):
    """Joined flange and web courses; tiles sit on the flange shoulders."""
    x,y,X,Y=inner.bounds
    us=nominal_courses(x,X,pitch);vs=nominal_courses(y,Y,pitch)
    def rails(w):
        return clip(inner,union([inner.difference(inner.buffer(-w/2,join_style="mitre")),
            *(box(a-w/2,y,a+w/2,Y) for a in us[1:-1]),
            *(box(x,b-w/2,X,b+w/2) for b in vs[1:-1]),
            holes.buffer(w/2,join_style="mitre").difference(holes) if not holes.is_empty else holes]))
    flange=diff(rails(width),holes)
    web=diff(rails(.005),holes)
    if flange.intersection(penetrations).area>1e-8:
        raise ValueError("Ceiling suspension penetration crosses a T rail")
    tiles={}
    for i,(a,A) in enumerate(zip(us,us[1:])):
        for j,(b,B) in enumerate(zip(vs,vs[1:])):
            g=diff(clip(inner,box(a,b,A,B)),union([web,holes,penetrations]))
            if g.area>1e-6:tiles[i,j]=g
    stations=[(a,b) for a in us[1:-1] for b in vs[1:-1]
              if web.covers(Point(a,b)) and not holes.buffer(.03).covers(Point(a,b))]
    return flange,web,tiles,stations

def baffle_plan(inner,pitch,width):
    """Parallel blades clipped to the real footprint; transverse top carriers."""
    x,y,X,Y=inner.bounds
    if not .035<=width<=.12 or pitch<width+.05:raise ValueError("Invalid baffle width/pitch")
    count=max(1,math.floor((X-x)/pitch))
    xs=[(x+X)/2+(i-(count-1)/2)*pitch for i in range(count)]
    blades=[clip(inner,box(a-width/2,y,a+width/2,Y)) for a in xs]
    n=max(1,math.ceil((Y-y)/1.2))
    ys=[y+(j+.5)*(Y-y)/n for j in range(n)]
    carriers=[clip(inner,box(x,b-.018,X,b+.018)) for b in ys]
    stations=[(a,b) for a in xs[::max(1,len(xs)//3)] for b in ys
              if inner.covers(Point(a,b).buffer(.012))]
    return blades,carriers,stations

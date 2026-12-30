"""Metric planar service routes and swept circular pipe meshes.

Routes use explicit XY waypoints and a common horizontal axis elevation.
The route footprint is shared by geometry, supports and clearance checks.
No routing through fire compartments or hydraulic/airflow sizing is implied.
"""
import math
import shapely as sh
from shapely.geometry import LineString, Polygon, box, Point
from shapely.affinity import affine_transform

GRID=1e-7

def route_frame(points):
    pts=[tuple(map(float,p)) for p in points]
    if len(pts)<2 or any(len(p)!=2 or not all(math.isfinite(v) for v in p) for p in pts):
        raise ValueError("Service route needs finite XY points")
    tangents=[]
    for a,b in zip(pts,pts[1:]):
        dx,dy=b[0]-a[0],b[1]-a[1];length=math.hypot(dx,dy)
        if length<.20:raise ValueError("Service route segment too short")
        tangents.append((dx/length,dy/length))
    normals=[(-y,x) for x,y in tangents]
    offsets=[normals[0]]
    for n,m in zip(normals,normals[1:]):
        dot=n[0]*m[0]+n[1]*m[1]
        if dot<-.50:raise ValueError("Service turn exceeds 120 degrees")
        offsets.append(((n[0]+m[0])/(1+dot),(n[1]+m[1])/(1+dot)))
    offsets.append(normals[-1])
    if not LineString(pts).is_simple:raise ValueError("Self-intersecting service route")
    return pts,tangents,offsets

def strip(points,width):
    if not math.isfinite(width) or width<=0:raise ValueError("Invalid route width")
    pts,_,offsets=route_frame(points)
    left=[(p[0]+n[0]*width/2,p[1]+n[1]*width/2) for p,n in zip(pts,offsets)]
    right=[(p[0]-n[0]*width/2,p[1]-n[1]*width/2) for p,n in zip(pts,offsets)]
    g=Polygon(left+right[::-1])
    if not g.is_valid or g.area<=1e-6:raise ValueError("Service route folds over itself")
    return sh.set_precision(g,GRID)

def pipe_mesh(points,radius,wall,z,sides=16):
    """Mitered circular hollow tube, returned as indexed vertices/faces.

    The cross section remains a true circle perpendicular to each straight
    segment; miter planes meet without intersecting elbows or missing caps.
    """
    if not all(math.isfinite(v) for v in (radius,wall,z)) or not .012<=radius<=.50 or not .001<=wall<radius*.5 or sides<8 or sides%4:
        raise ValueError("Invalid pipe section")
    pts,_,offsets=route_frame(points)
    strip(points,2*radius) # same non-folding constraint as rectangular routes
    vertices=[]
    for p,n in zip(pts,offsets):
        for r in (radius,radius-wall):
            for k in range(sides):
                angle=2*math.pi*k/sides
                d=r*math.cos(angle)
                vertices.append((p[0]+n[0]*d,p[1]+n[1]*d,z+r*math.sin(angle)))
    faces=[]
    def index(i,j,k):return i*2*sides+j*sides+k%sides
    def quad(a,b,c,d):faces.extend(((a,b,c),(a,c,d)))
    for i in range(len(pts)-1):
        for k in range(sides):
            for j in (0,1):
                a,b,c,d=index(i,j,k),index(i+1,j,k),index(i+1,j,k+1),index(i,j,k+1)
                if j==0:quad(d,c,b,a)
                else:quad(a,b,c,d)
    for k in range(sides):
        quad(index(0,0,k),index(0,1,k),index(0,1,k+1),index(0,0,k+1))
        i=len(pts)-1
        quad(index(i,0,k+1),index(i,1,k+1),index(i,1,k),index(i,0,k))
    return vertices,faces

def stations(points,pitch,margin=.18):
    """Support stations on straight segments, clear of mitred turns."""
    if not math.isfinite(pitch) or pitch<.3 or not math.isfinite(margin) or margin<=0:
        raise ValueError("Invalid support spacing")
    pts,tangents,_=route_frame(points)
    out=[]
    for a,b,(u,v) in zip(pts,pts[1:],tangents):
        length=math.dist(a,b)
        if length<2*margin+.05:continue
        n=max(1,math.ceil((length-2*margin)/pitch))
        for i in range(n):
            d=margin+(length-2*margin)*(i+.5)/n
            out.append((a[0]+u*d,a[1]+v*d,u,v))
    return out

def local_rect(station,rect):
    x,y,u,v=station
    return sh.set_precision(affine_transform(box(*rect),(u,-v,v,u,x,y)),GRID)

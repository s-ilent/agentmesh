"""Piecewise-planar hip roofs on unions of rectangular, oriented wings.

Each hip is the lower envelope of its four inward eave planes. A compound
roof is the upper envelope of these roofs over their respective footprints.
Resolve the envelope in 2D before extrusion: no overlapping roof solids.
Requires Shapely 2.1. Heights are vertical metres relative to the deck.
"""
from math import cos, sin, radians, tan, isfinite, hypot
import shapely as sh
from shapely.geometry import Polygon, box, LineString, Point
from shapely.affinity import affine_transform

GRID=1e-7

def union(gs):return sh.union_all(list(gs),grid_size=GRID)
def polygons(g):
    return [sh.orient_polygons(p) for p in sh.get_parts(g) if p.geom_type=='Polygon' and p.area>1e-9]
def height(plane,x,y):return plane[0]*x+plane[1]*y+plane[2]
def intersection(a,b):return sh.intersection(a,b,grid_size=GRID)
def sub(a,b):return tuple(x-y for x,y in zip(a,b))

def resolve_wing(spec,eave):
    if set(spec)-{'center','length','width','heading_deg','pitch_deg'}:
        raise ValueError('Unknown hip wing option')
    x,y=spec['center'];L=spec['length']/2;W=spec['width']/2
    angle=spec.get('heading_deg',0);pitch=spec.get('pitch_deg',26)
    if not all(isfinite(v) for v in (x,y,L,W,angle,pitch,eave)) or min(L,W)<.75 or not 5<=pitch<=60:
        raise ValueError('Invalid hip wing dimensions')
    c,s=cos(radians(angle)),sin(radians(angle));m=tan(radians(pitch))
    footprint=sh.set_precision(affine_transform(box(-L,-W,L,W),(c,-s,s,c,x,y)),GRID)
    planes=[]
    for a,b,d in [(c,s,L),(-c,-s,L),(-s,c,W),(s,-c,W)]:
        A,B=m*a,m*b
        planes.append((A,B,eave+m*d-A*x-B*y))
    return footprint,planes

def equality_line(bounds,delta):
    a,b,c=delta
    n=hypot(a,b)
    if n<1e-10:return LineString()
    x,y,X,Y=bounds
    cx,cy=(x+X)/2,(y+Y)/2
    d=(a*cx+b*cy+c)/n
    px,py=cx-d*a/n,cy-d*b/n
    span=hypot(X-x,Y-y)+1
    return LineString([(px-b/n*span,py+a/n*span),(px+b/n*span,py-a/n*span)])

def resolve_hips(wings,*,eave_height=.25):
    """Resolve connected, hole-free wing union with continuous roof heights.

    Build one noded planar arrangement, then classify each cell by the
    winning roof plane. This avoids independently clipped near-coincident
    edges and preserves real hip/valley seams. Not a general straight skeleton.
    """
    if not 1<=len(wings)<=8 or not isfinite(eave_height) or not .10<=eave_height<=2.5:
        raise ValueError('Invalid compound roof settings')
    rows=[resolve_wing(w,eave_height) for w in wings]
    footprint=union(p for p,_ in rows)
    if footprint.geom_type!='Polygon' or footprint.interiors or not footprint.is_valid:
        raise ValueError('Hip wings must form one connected hole-free plan')
    lines=[p.boundary for p,_ in rows]
    def add_line(region,delta):
        line=equality_line(region.bounds,delta)
        if line.is_empty:return
        clip=intersection(region,line)
        lines.extend(p for p in sh.get_parts(clip) if p.geom_type=='LineString' and p.length>1e-7)
    for i,(g,planes) in enumerate(rows):
        for j,p in enumerate(planes):
            for q in planes[:j]:add_line(g,sub(p,q))
        for other,other_planes in rows[:i]:
            overlap=intersection(g,other)
            if overlap.area<1e-8:continue
            for p in planes:
                for q in other_planes:add_line(overlap,sub(p,q))
    visible=[]
    for cell in sh.get_parts(sh.polygonize(sh.get_parts(union(lines)))):
        if cell.area<1e-9:continue
        p=cell.representative_point()
        candidates=[min(planes,key=lambda q:height(q,p.x,p.y))
                    for g,planes in rows if g.covers(p)]
        if candidates:visible.append((cell,max(candidates,key=lambda q:height(q,p.x,p.y))))
    groups={}
    for p,plane in visible:
        key=tuple(round(v,10) for v in plane)
        groups.setdefault(key,[]).append(p)
    facets=[(p,plane) for plane,gs in sorted(groups.items()) for p in polygons(union(gs))]
    coverage=union(g for g,_ in facets)
    error=coverage.symmetric_difference(footprint).area
    overlap=sum(g.area for g,_ in facets)-coverage.area
    if max(error,overlap)>1e-5:raise ValueError(f'Roof plan coverage/overlap {error:g}/{overlap:g}')
    seams=[];max_gap=0.
    for i,(g,plane) in enumerate(facets):
        for j,(other,other_plane) in enumerate(facets[:i]):
            shared=intersection(g.boundary,other.boundary)
            linework=[p for p in sh.get_parts(shared) if p.geom_type=='LineString' and p.length>1e-7]
            if not linework:continue
            merged=sh.line_merge(union(linework))
            for edge in sh.get_parts(merged):
                if edge.geom_type!='LineString' or edge.length<1e-5:continue
                points=list(edge.coords)
                gap=max(abs(height(plane,*p)-height(other_plane,*p)) for p in points)
                max_gap=max(max_gap,gap)
                if gap>2e-6:raise ValueError('Discontinuous roof seam')
                a,b=points[0],points[-1];dx,dy=b[0]-a[0],b[1]-a[1];norm=hypot(dx,dy)
                if norm<1e-6:continue
                mid=edge.interpolate(.5,normalized=True)
                step=min(.0001,edge.length/20)
                test=[(mid.x-dy/norm*step,mid.y+dx/norm*step),(mid.x+dy/norm*step,mid.y-dx/norm*step)]
                p=next((p for p in test if g.covers(Point(*p))),None)
                if p is None:continue
                convex=height(plane,*p)<height(other_plane,*p)
                slope=abs(height(plane,*a)-height(plane,*b))/norm
                kind=('ridge' if slope<1e-6 else 'hip') if convex else 'valley'
                seams.append(dict(kind=kind,facets=[j,i],vertices=[[x,y,height(plane,x,y)] for x,y in points],length_m=edge.length))
    for g,plane in facets:
        for edge in sh.get_parts(intersection(g.boundary,footprint.boundary)):
            if edge.geom_type=='LineString' and not edge.is_empty:
                max_gap=max(max_gap,max(abs(height(plane,*p)-eave_height) for p in edge.coords))
    if max_gap>2e-6:raise ValueError('Discontinuous roof eave')
    return dict(footprint=footprint,facets=facets,seams=seams,
                coverage_error_m2=error,overlap_m2=max(0.,overlap),max_seam_gap_m=max_gap)


def extend_eaves(wings, *, eave_height, overhang):
    """Extend equal-pitch hip wings by an actual horizontal overhang.

    Shift the expanded envelope down by overhang * tan(pitch). This retains
    the original bearing planes inside the wall footprint, unlike scaling
    the roof or applying a new unrelated pitch. Mixed-pitch overhangs need
    separate eave datums and are deliberately rejected.
    """
    if not isfinite(overhang) or not 0<=overhang<=.80:
        raise ValueError("Invalid roof overhang")
    if overhang==0:return resolve_hips(wings,eave_height=eave_height)
    pitches={w.get("pitch_deg",26) for w in wings}
    if len(pitches)!=1:raise ValueError("Continuous overhang requires equal wing pitches")
    shift=overhang*tan(radians(next(iter(pitches))))
    if eave_height-shift<.10:raise ValueError("Overhang falls below minimum eave datum")
    extended=[dict(w,length=w["length"]+2*overhang,width=w["width"]+2*overhang) for w in wings]
    result=resolve_hips(extended,eave_height=eave_height)
    result["facets"]=[(g,(a,b,c-shift)) for g,(a,b,c) in result["facets"]]
    for seam in result["seams"]:
        seam["vertices"]=[[x,y,z-shift] for x,y,z in seam["vertices"]]
    result["eave_height"]=eave_height-shift
    return result

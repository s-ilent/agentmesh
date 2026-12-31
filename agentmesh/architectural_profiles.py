"""Architectural section profiles and oriented wall-backed path resolution.

Use the common junction sweep. The boundary is the actual finished wall
face, and positive section X faces into the room. The original boundary
orientation is retained when a reserved volume interrupts a run.
"""
import math
import numpy as np
import shapely as sh
from shapely.geometry import LineString,Point,Polygon
from shapely.ops import substring
from agentmesh.curves import junction_sweep

DEFAULTS=dict(skirting=True,cove=True,chair_rail=False,window_frames=True,
              skirting_depth=.035,skirting_height=.10,cove_depth=.035,
              cove_height=.085,chair_depth=.022,chair_height=.055,
              chair_elevation=.94,frame_chamfer=.003)

def settings(raw):
    if raw is None or raw is False:return None
    if raw is True:raw={}
    if not isinstance(raw,dict) or set(raw)-set(DEFAULTS):
        raise ValueError("Unknown architectural profile option")
    p={**DEFAULTS,**raw}
    for k in ("skirting","cove","chair_rail","window_frames"):
        if not isinstance(p[k],bool):raise ValueError(k+": expected boolean")
    for k,lo,hi in (("skirting_depth",.012,.045),("skirting_height",.06,.18),
                    ("cove_depth",.012,.045),("cove_height",.045,.15),
                    ("chair_depth",.008,.035),("chair_height",.025,.09),
                    ("chair_elevation",.65,1.25),("frame_chamfer",.001,.008)):
        v=p[k]
        if isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or not lo<=v<=hi:
            raise ValueError(k+": invalid metric dimension")
    return p

def moulding(kind,depth,height):
    """One-sided extruded profiles, all on the room side of the wall face."""
    if not all(math.isfinite(v) and v>0 for v in (depth,height)):
        raise ValueError("Invalid moulding dimensions")
    if kind=="skirting":
        return [(0,0),(depth,0),(depth,height*.72),(.86*depth,height*.84),
                (.55*depth,height*.91),(.55*depth,height),(0,height)]
    if kind=="cove":
        # Concave bevelled cove, broad at the ceiling and thin at the wall.
        return [(0,0),(.17*depth,0),(.17*depth,.17*height),
                (.25*depth,.40*height),(.47*depth,.67*height),
                (.78*depth,.84*height),(depth,.87*height),(depth,height),(0,height)]
    if kind=="chair":
        return [(0,0),(.55*depth,0),(.55*depth,.12*height),
                (depth,.25*height),(depth,.75*height),(.55*depth,.88*height),
                (.55*depth,height),(0,height)]
    raise ValueError("Unknown moulding profile")

def window_section(width,depth,chamfer):
    if not all(math.isfinite(v) and v>0 for v in (width,depth,chamfer)) or chamfer>=min(width,depth)/4:
        raise ValueError("Window frame chamfer exceeds section")
    w=width/2;d=depth/2;c=chamfer
    return [(-w+c,-d),(w-c,-d),(w,-d+c),(w,d-c),
            (w-c,d),(-w+c,d),(-w,d-c),(-w,-d+c)]

def perimeter_frame(segment,sill,head,width,depth,chamfer):
    """Single closed frame ring in the aperture plane, exact outer extents."""
    (x,y),(X,Y)=segment
    length=math.hypot(X-x,Y-y)
    if min(length,head-sill)<=2*width+.05:raise ValueError("Frame opening too small")
    u,v=(X-x)/length,(Y-y)/length
    def xyz(s,z):return (x+u*s,y+v*s,z)
    path=[xyz(width/2,sill+width/2),xyz(length-width/2,sill+width/2),
          xyz(length-width/2,head-width/2),xyz(width/2,head-width/2)]
    return junction_sweep(path,window_section(width,depth,chamfer),
                          closed=True,up=(v,-u,0),join="mitre")

def wall_runs(region,blocked,depth,*,mitre_limit=3.):
    """Extract oriented, safely terminated runs on actual room wall loops.

    The mask includes the full mitre reach, not just the centerline.
    Retain each connected run across original convex/reentrant corners.
    An acute or too-short corner is broken into clear runs rather than
    cutting through the finished wall. Never invent unsupported backing.
    """
    if region.is_empty:return []
    result=[]
    for poly in sh.get_parts(sh.orient_polygons(region)):
        if poly.geom_type!="Polygon":continue
        for ring in (poly.exterior,*poly.interiors):
            line=LineString(ring.coords)
            coords=np.asarray(ring.coords)[:-1]
            mask=blocked.buffer(depth*mitre_limit+.003,join_style="mitre") if not blocked.is_empty else blocked
            # Explicitly reserve turns that exceed the wall-backed miter
            # limit. Unlike a free-standing rail, a bevel here would move
            # the back of the trim away from (or into) the wall.
            for i,p in enumerate(coords):
                a=p-coords[i-1];b=coords[(i+1)%len(coords)]-p
                A=np.linalg.norm(a);B=np.linalg.norm(b)
                cosine=float(np.clip((a@b)/(A*B),-1,1))
                ratio=math.sqrt(2/max(1e-12,1+cosine))
                if ratio>mitre_limit or min(A,B)<depth*1.5:
                    mask=sh.union(mask,Point(p).buffer(depth*mitre_limit+.006))
            if mask.is_empty or not line.intersects(mask):
                result.append((list(ring.coords)[:-1],True));continue
            # Difference along the ring preserves cyclic path orientation.
            # Locate retained intervals by their distance on the source
            # edge, then merge adjacent intervals, including the seam.
            intervals=[];station=0.
            for p,q in zip(line.coords,list(line.coords)[1:]):
                edge=LineString([p,q]);length=edge.length
                cut=sh.difference(edge,mask)
                for piece in sh.get_parts(cut):
                    if piece.geom_type!="LineString" or piece.length<1e-7:continue
                    ends=sorted(edge.project(Point(x)) for x in (piece.coords[0],piece.coords[-1]))
                    intervals.append((station+ends[0],station+ends[1]))
                station+=length
            merged=[]
            for a,b in sorted(intervals):
                if merged and a-merged[-1][1]<1e-7:merged[-1]=(merged[-1][0],b)
                else:merged.append((a,b))
            if len(merged)>1 and merged[0][0]<1e-7 and station-merged[-1][1]<1e-7:
                a,b=merged.pop();c,d=merged.pop(0)
                run=list(substring(line,a,station).coords)+list(substring(line,0,d).coords)[1:]
                if station-a+d>=depth*3:result.append((run,False))
            for a,b in merged:
                if b-a>=depth*3:result.append((list(substring(line,a,b).coords),False))
    return result

def backed_sweep(region,blocked,kind,depth,height,z):
    """Generate joined mouldings on each uninterrupted finished-wall run."""
    profile=moulding(kind,depth,height)
    result=[]
    for run,closed in wall_runs(region,blocked,depth):
        # End cuts near a corner can leave a tiny unsupported return.
        # Remove that return at the nearest complete corner, not an
        # arbitrary short fragment of a folded profile.
        if not closed:
            while len(run)>2 and math.dist(run[0],run[1])<depth*1.7:run=run[1:]
            while len(run)>2 and math.dist(run[-1],run[-2])<depth*1.7:run=run[:-1]
        if len(run)<2 or LineString(run).length<depth*3:continue
        data=junction_sweep([(*p,z) for p in run],profile,upright=True,
                            closed=closed,join="mitre",mitre_limit=3.)
        result.append(data)
    return result

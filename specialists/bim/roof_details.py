"""Metric roof edge and framing schedules on the solved hip roof envelope.

This module operates on plan polygons only. The compound roof receiver
lifts these polygons onto their actual roof planes, retains the original
bearing ring, and exports each closed architectural component to IFC.
"""
import math
import shapely as sh
from shapely.geometry import box, LineString, Polygon
from shapely.affinity import affine_transform
from agentmesh.roof_plan import union, intersection, polygons

DEFAULTS=dict(overhang=.22,soffit_depth=.025,fascia_width=.035,fascia_drop=.085,
              gutter_width=.13,gutter_depth=.075,gutter_wall=.012,
              flashing_width=.14,flashing_depth=.016,rafter_pitch=.72,
              rafter_width=.075,rafter_depth=.16)

def settings(raw):
    if raw is None or raw is False:return None
    if raw is True:raw={}
    if not isinstance(raw,dict) or set(raw)-set(DEFAULTS):
        raise ValueError("Unknown roof detailing option")
    p={**DEFAULTS,**raw}
    if not all(isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v) and v>0 for v in p.values()):
        raise ValueError("Roof detail dimensions must be positive finite metres")
    if not (.12<=p["overhang"]<=.80 and .008<=p["soffit_depth"]<=.06 and
            .012<=p["fascia_width"]<p["overhang"]/2 and .035<=p["fascia_drop"]<=.25 and
            .05<=p["gutter_width"]<=.30 and .025<=p["gutter_depth"]<=.18 and
            .004<=p["gutter_wall"]<min(p["gutter_width"]/3,p["gutter_depth"]/2) and
            .05<=p["flashing_width"]<=.35 and .003<=p["flashing_depth"]<=.04 and
            .25<=p["rafter_pitch"]<=2 and .035<=p["rafter_width"]<p["rafter_pitch"]/3 and
            .06<=p["rafter_depth"]<=.30):
        raise ValueError("Roof detailing section out of range")
    return p

def difference(a,b):return sh.difference(a,b,grid_size=1e-7)
def offset(p,d):return sh.set_precision(p.buffer(d,join_style="mitre",mitre_limit=4),1e-7)

def edge_layout(base,outer,eave,p):
    """Joined soffit/fascia and a continuous open channel.

    Gutter geometry is flat at the roof eave datum. It depicts an open
    channel section, not downpipes, drainage falls or a hydraulic design.
    """
    if not outer.buffer(1e-7).covers(base):
        raise ValueError("Overhang does not enclose original bearing footprint")
    fascia_inner=offset(outer,-p["fascia_width"])
    soffit=difference(fascia_inner,base)
    fascia=difference(outer,fascia_inner)
    gutter_inner=offset(outer,p["gutter_wall"])
    gutter_outer=offset(outer,p["gutter_width"])
    gutter_lip=offset(outer,p["gutter_width"]-p["gutter_wall"])
    # The fascia is inboard of the channel and the inner lip touches it.
    gutter=difference(gutter_outer,outer)
    lips=union([difference(gutter_inner,outer),difference(gutter_outer,gutter_lip)])
    lo=eave-p["fascia_drop"]
    if lo-p["soffit_depth"]<=.005:
        raise ValueError("Roof edge detail conflicts with bearing deck elevation")
    return dict(soffit=soffit,fascia=fascia,gutter=gutter,lips=lips,
                soffit_top=lo,soffit_bottom=lo-p["soffit_depth"],
                gutter_bottom=lo-p["soffit_depth"],gutter_top=lo-p["soffit_depth"]+p["gutter_depth"])

def flashing_layout(plan,p,holes):
    by_kind={}
    for seam in plan["seams"]:
        kind="valley" if seam["kind"]=="valley" else "ridge"
        line=LineString([v[:2] for v in seam["vertices"]])
        by_kind.setdefault(kind,[]).append(line.buffer(p["flashing_width"]/2,cap_style="flat",join_style="mitre"))
    occupied=Polygon()
    result=[]
    # Valleys get priority at a junction; each cap is lifted to the adjacent
    # roof plane independently so it cannot cross or bridge a discontinuity.
    for kind in ("valley","ridge"):
        area=difference(intersection(union(by_kind.get(kind,[])),plan["footprint"]),
                        union([holes,occupied]))
        result.append((kind,area))
        occupied=union([occupied,area])
    return result

def rafter_layout(facet,plane,opening,holes,p):
    """Parallel along-slope timber strips clipped to one exact roof facet."""
    a,b,_=plane
    norm=math.hypot(a,b)
    if norm<1e-8:raise ValueError("Cannot frame flat roof facet")
    u,v=a/norm,b/norm
    # Local X climbs the slope, Y runs along the eave.
    local=affine_transform(intersection(facet,opening),(u,v,-v,u,0,0))
    if local.is_empty:return []
    x,y,X,Y=local.bounds
    step=p["rafter_pitch"];width=p["rafter_width"]
    count=max(1,math.ceil((Y-y)/step))
    out=[]
    for i in range(count):
        center=y+(Y-y)*(i+.5)/count
        strip=intersection(local,box(x-.01,center-width/2,X+.01,center+width/2))
        world=sh.set_precision(affine_transform(strip,(u,-v,v,u,0,0)),1e-7)
        world=difference(world,holes)
        for g in polygons(world):
            # Avoid tiny offcuts at hips, valleys and skylight corners.
            if g.area>=width*.12:out.append(g)
    return out

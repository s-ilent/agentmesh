"""Modular glazed bays and wall-backed exterior shading in metric coordinates."""
import math
from shapely.geometry import box
from shapely import union_all
from agentmesh.architectural_detail import glazing_grid


def curtain_schedule(length,lo,hi,width,style,config):
    """Reuse the welded frame schedule; choose opaque infill by column/row."""
    if not isinstance(config,dict) or set(config)-{"pitch","transoms","opaque_bays"}:
        raise ValueError("Unknown curtain wall option")
    pitch=config.get("pitch",style["mullion_pitch"])
    transoms=config.get("transoms",style["transoms"])
    if not isinstance(transoms,(list,tuple)):raise ValueError("Transoms must be a list")
    schedule=glazing_grid(length,lo,hi,width,pitch,transoms=transoms)
    panes=[r for role,r in schedule if role=="pane"]
    xs=sorted({r[0] for r in panes});ys=sorted({r[1] for r in panes})
    opaque=set()
    for bay in config.get("opaque_bays",[]):
        if (not isinstance(bay,(list,tuple)) or len(bay)!=2 or
                any(type(i) is not int for i in bay) or
                not 0<=bay[0]<len(xs) or not 0<=bay[1]<len(ys) or tuple(bay) in opaque):
            raise ValueError("Invalid or duplicate opaque curtain bay")
        opaque.add(tuple(bay))
    return [("spandrel" if role=="pane" and (xs.index(r[0]),ys.index(r[1])) in opaque else role,r)
            for role,r in schedule]


def louvre_courses(length,lo,hi,*,projection=.32,pitch=.34,blade=.035,jamb=.08):
    """One joined blade and jamb bracket footprint per elevation.

    Local Y is outward from the exterior wall face. The two returns
    sit entirely on solid jamb backing, not glass or an opening reveal.
    """
    if not all(math.isfinite(v) for v in (length,lo,hi,projection,pitch,blade,jamb)):
        raise ValueError("Nonfinite louvre dimension")
    if (length<.65 or not .14<=projection<=.65 or not .14<=pitch<=.65
            or not .018<=blade<=.075 or not .045<=jamb<=.18
            or blade+.05>=pitch or hi-lo<2*blade+.12):
        raise ValueError("Invalid louvre dimensions")
    n=max(1,math.floor((hi-lo-blade)/pitch)+1)
    start=(lo+hi-(n-1)*pitch-blade)/2
    if n>24:raise ValueError("Too many louvre blades")
    field=union_all([box(-jamb,projection-.085,length+jamb,projection),
                     box(-jamb,0,0,projection-.085),
                     box(length,0,length+jamb,projection-.085)])
    return [(field,start+i*pitch,start+i*pitch+blade) for i in range(n)]

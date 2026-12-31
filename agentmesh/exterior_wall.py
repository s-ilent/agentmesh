"""Layered exterior construction inside the existing structural envelope.

The outdoor half of the resolved perimeter is partitioned by nested
offsets, including reentrant courtyard corners and nonorthogonal edges.
Interior wall and exterior footprint remain unchanged.
"""
import math
import shapely as sh
from shapely.geometry import Polygon
from agentmesh.wall_plan import union,diff,intersect

DEFAULTS=dict(cladding=.022,insulation=.040,sheathing=.012,reveal=.006,
              joined_surrounds=True,corner_flashing=True)

def settings(raw,thickness):
    if raw is None or raw is False:return None
    if raw is True:raw={}
    if not isinstance(raw,dict) or set(raw)-set(DEFAULTS):
        raise ValueError("Unknown exterior assembly option")
    p={**DEFAULTS,**raw}
    for k in ("joined_surrounds","corner_flashing"):
        if not isinstance(p[k],bool):raise ValueError(k+": expected boolean")
    for k in ("cladding","insulation","sheathing","reveal"):
        v=p[k]
        if not isinstance(v,(int,float)) or isinstance(v,bool) or not math.isfinite(v) or v<=0:
            raise ValueError(k+": invalid exterior layer dimension")
    if sum(p[k] for k in ("cladding","insulation","sheathing"))>thickness/2-.025 or not .003<=p["reveal"]<=.012:
        raise ValueError("Exterior build-up exceeds available half-wall")
    return p

def layers(inside,wall,base_core,base_skin,thickness,config):
    """Disjoint nested outside layers, without enlarging the wall envelope."""
    outside=diff(union([base_core,base_skin]),inside)
    r=thickness/2
    outer=outside
    rows=[]
    for key,role in (("cladding","Cladding"),("insulation","ExteriorInsulation"),
                     ("sheathing","ExteriorSheathing")):
        r-=config[key]
        remaining=intersect(outside,inside.buffer(r,join_style="mitre"))
        field=diff(outer,remaining)
        rows.append((key,role,field))
        outer=remaining
    claimed=union(g for _,_,g in rows)
    # Any original exterior skin left behind is structural backing.
    core=union([diff(base_core,claimed),diff(diff(base_skin,inside),claimed)])
    skin=intersect(base_skin,inside)
    fields=[core,skin,*[g for _,_,g in rows]]
    before=union([base_core,base_skin])
    after=union(fields)
    if before.symmetric_difference(after).area>1e-6 or sum(p.area for p in fields)-after.area>1e-6:
        raise ValueError("Exterior layer coverage is incomplete or overlapping")
    return core,skin,rows

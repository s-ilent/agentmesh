"""Resolve room-local suite transforms and actual tiled floor finish zones."""
import math
import shapely as sh
from shapely.geometry import Polygon
from agentmesh.architectural_detail import StairFrame
from build import union
from wall_geometry import clear_room

def prepare(recipe,indoor):
    suites=recipe.get("room_suites",[])
    if not suites:return []
    names=set();wet=[];expanded=list(recipe.get("fitouts",[]))
    for spec in suites:
        if set(spec)-{"name","room","origin","heading_deg","fixtures","wet_floor"}:
            raise ValueError("Unknown room suite option")
        name=spec["name"];room=spec["room"];heading=spec.get("heading_deg",0)
        if not name or name in names or room not in indoor:
            raise ValueError("Invalid or duplicate room suite")
        names.add(name)
        frame=StairFrame(tuple(spec["origin"]),heading)
        for fixture in spec["fixtures"]:
            if "room" in fixture:raise ValueError(name+": fixture cannot override suite room")
            row=dict(fixture)
            row["name"]=name+" / "+row["name"]
            row["room"]=room;row["origin"]=frame.xy(*row["origin"])
            row["heading_deg"]=heading+row.get("heading_deg",0)
            expanded.append(row)
        if "wet_floor" in spec:
            g=sh.set_precision(Polygon([frame.xy(*p) for p in spec["wet_floor"]]),1e-7)
            clear=clear_room(recipe,room,indoor[room])
            if not g.is_valid or g.area<.4 or g.interiors or not clear.buffer(1e-7).covers(g):
                raise ValueError(name+": invalid wet floor patch")
            if any(g.intersection(p).area>1e-7 for _,p in wet):
                raise ValueError(name+": overlapping wet floor zones")
            wet.append((name,g))
    recipe["fitouts"]=expanded
    return wet

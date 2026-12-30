"""Resolved wall clearance helpers."""
import shapely as sh
from shapely.geometry import shape,mapping
from agentmesh.wall_plan import resolve

def prepare(recipe,indoor,wall,core):
    resolved,base_core,custom,report=resolve(recipe,indoor,wall,core)
    if not custom:return wall,core,[],[]
    recipe["wall_section_result"]=report
    recipe["resolved_wall_clear"]={n:mapping(sh.difference(p,resolved,grid_size=1e-7))
                                    for n,p in indoor.items()}
    return resolved,base_core,custom,report

def clear_room(recipe,name,p,inset=0):
    rows=recipe.get("resolved_wall_clear",{})
    if name not in rows:
        return p.buffer(-recipe["wall_thickness"]/2-inset,join_style="mitre")
    g=shape(rows[name])
    return g.buffer(-inset,join_style="mitre") if inset else g

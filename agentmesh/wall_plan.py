"""Resolve thinner interior wall layers on a noded shared room graph.

Structural walls own mixed junctions; lightweight sections replace only
their exclusive portions of the original mitred envelope.
"""
import math
import shapely as sh
from shapely.geometry import Polygon,LineString,box
from shapely.affinity import affine_transform

GRID=1e-7
def union(gs):return sh.union_all(list(gs),grid_size=GRID)
def diff(a,b):return sh.difference(a,b,grid_size=GRID)
def intersect(a,b):return sh.intersection(a,b,grid_size=GRID)
def buffer(g,r):
    return sh.set_precision(g.buffer(r,cap_style="square",join_style="mitre",mitre_limit=3),GRID)

def profiles(recipe,indoor):
    t=recipe["wall_thickness"];rows={}
    for spec in recipe.get("wall_sections",[]):
        if set(spec)-{"rooms","thickness","lining","construction","stud_pitch","stud_width"}:
            raise ValueError("Unknown wall section option")
        key=frozenset(spec["rooms"])
        if len(spec["rooms"])!=2 or len(key)!=2 or key in rows or not key<=set(indoor):
            raise ValueError("Wall section requires unique indoor room pair")
        if indoor[spec["rooms"][0]].boundary.intersection(indoor[spec["rooms"][1]].boundary).length<.10:
            raise ValueError("Wall section requires shared boundary")
        width=spec["thickness"];lining=spec.get("lining",.013)
        pitch=spec.get("stud_pitch",.60);stud=spec.get("stud_width",.045)
        construction=spec.get("construction","stud")
        if not all(math.isfinite(v) for v in (width,lining,pitch,stud)) or not (
            .085<=width<=t and .008<=lining<=.025 and width-2*lining>=.045 and
            .30<=pitch<=1.2 and .025<=stud<=.075 and construction in ("stud","masonry")):
            raise ValueError("Invalid interior wall section")
        rows[key]=dict(thickness=width,lining=lining,construction=construction,
                       stud_pitch=pitch,stud_width=stud)
    return rows

def resolve(recipe,indoor,baseline,baseline_core):
    rules=profiles(recipe,indoor)
    if not rules:return baseline,baseline_core,[],[]
    t=recipe["wall_thickness"]
    graph=union(p.boundary for p in indoor.values())
    edges=[]
    for line in sh.get_parts(graph):
        if line.geom_type!="LineString":continue
        for a,b in zip(line.coords,list(line.coords)[1:]):
            if math.dist(a,b)<1e-6:continue
            edge=LineString(sorted((a,b)))
            owners=frozenset(n for n,p in indoor.items()
                             if edge.difference(p.boundary.buffer(1e-6)).length<1e-6)
            if not owners:raise ValueError("Unowned wall graph edge")
            edges.append((edge,owners))
    groups={key:[e for e,owners in edges if owners==key] for key in rules}
    if any(not es for es in groups.values()):raise ValueError("Wall section has no resolved edges")
    default_edges=[e for e,key in edges if key not in rules]
    protected=intersect(baseline,buffer(sh.line_merge(union(default_edges)),t/2))
    masks={key:intersect(baseline,buffer(sh.line_merge(union(es)),t/2)) for key,es in groups.items()}
    replace=diff(union(masks.values()),protected)
    default=diff(baseline,replace)
    claimed=default;custom=[];report=[]
    for key in sorted(rules,key=lambda k:(-rules[k]["thickness"],tuple(sorted(k)))):
        rule=rules[key];es=groups[key]
        axis=sh.line_merge(union(es));width=rule["thickness"];lining=rule["lining"]
        outer=diff(intersect(buffer(axis,width/2),baseline),claimed)
        core=intersect(outer,buffer(axis,width/2-lining))
        skin=diff(outer,core);studs=Polygon()
        if rule["construction"]=="stud":
            strips=[]
            for edge in es:
                a,b=edge.coords;length=edge.length
                u,v=(b[0]-a[0])/length,(b[1]-a[1])/length
                n=max(1,math.ceil(length/rule["stud_pitch"]))
                for i in range(n+1):
                    x=length*i/n;s=rule["stud_width"]/2
                    strips.append(affine_transform(box(x-s,-width/2,x+s,width/2),
                                                    (u,-v,v,u,a[0],a[1])))
            studs=intersect(core,union(strips))
        infill=diff(core,studs);name=" / ".join(sorted(key))
        custom.append(dict(name=name,outer=outer,core=core,skin=skin,studs=studs,infill=infill,**rule))
        report.append(dict(rooms=sorted(key),thickness_m=width,lining_m=lining,
                           construction=rule["construction"],area_m2=outer.area,
                           core_m2=core.area,board_m2=skin.area,stud_m2=studs.area,
                           edge_length_m=sum(e.length for e in es),
                           segments=[list(e.coords) for e in es]))
        claimed=union([claimed,outer])
    wall=claimed;default_core=intersect(default,baseline_core)
    layers=[default_core,diff(default,default_core),*(g for row in custom for g in
            (row["infill"],row["studs"],row["skin"]))]
    coverage=union(layers)
    if coverage.symmetric_difference(wall).area>1e-6 or sum(g.area for g in layers)-coverage.area>1e-6:
        raise ValueError("Wall layer partition is not complete and disjoint")
    for es in groups.values():
        for edge in es:
            if edge.difference(wall.buffer(1e-7)).length>1e-6:
                raise ValueError("Unclosed wall junction")
    return wall,default_core,custom,report

def aperture_thickness(recipe,owners):
    for spec in recipe.get("wall_sections",[]):
        if frozenset(spec["rooms"])==frozenset(owners):return spec["thickness"]
    return recipe["wall_thickness"]

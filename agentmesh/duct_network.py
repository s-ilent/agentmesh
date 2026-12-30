"""Exact orthogonal, square-section duct graph receiver.

The external and internal envelopes are resolved together by horizontal
CSG sections. Junctions, bends and risers share one continuous lumen.
The geometry has constant nominal width, not pressure/flow sizing.
"""
import math
import shapely as sh
from shapely.geometry import Polygon, box

GRID=1e-7
def union(gs):return sh.union_all(list(gs),grid_size=GRID)
def diff(a,b):return sh.difference(a,b,grid_size=GRID)

def solve(spec,breaks=()):
    if set(spec)-{"name","width","wall","nodes","edges","crossings","terminals","plenums","support_pitch"}:
        raise ValueError("Unknown duct network option")
    width=spec.get("width",.18);wall=spec.get("wall",.012)
    if not all(math.isfinite(v) for v in (width,wall)) or not .10<=width<=.60 or not .003<=wall<width/4:
        raise ValueError("Invalid network section")
    nodes={k:tuple(round(float(v),7) for v in p) for k,p in spec["nodes"].items()}
    if len(nodes)<2 or len(set(nodes.values()))!=len(nodes) or any(len(p)!=3 or not all(math.isfinite(v) for v in p) for p in nodes.values()):
        raise ValueError("Invalid duct network nodes")
    links={k:[] for k in nodes}
    edges=[];seen=set()
    def segment_box(a,b,r,axis):
        lo=[min(x,y)-(0 if i==axis else r) for i,(x,y) in enumerate(zip(a,b))]
        hi=[max(x,y)+(0 if i==axis else r) for i,(x,y) in enumerate(zip(a,b))]
        return tuple(round(v,7) for v in (*lo,*hi))
    def cube(p,r):return tuple(round(x,7) for x in (*[v-r for v in p],*[v+r for v in p]))
    def overlap(a,b):return all(min(a[i+3],b[i+3])-max(a[i],b[i])>GRID for i in range(3))
    for edge in spec["edges"]:
        u,v=edge
        if u==v or u not in nodes or v not in nodes or tuple(sorted(edge)) in seen:
            raise ValueError("Invalid or duplicate duct edge")
        seen.add(tuple(sorted(edge)))
        a,b=nodes[u],nodes[v]
        axes=[i for i in range(3) if abs(a[i]-b[i])>GRID]
        if len(axes)!=1 or math.dist(a,b)<width+.10:raise ValueError("Duct edges must be orthogonal and sufficiently long")
        axis=axes[0]
        links[u].append(v);links[v].append(u)
        edges.append(dict(nodes=[u,v],axis=axis,a=a,b=b,
                          outer=segment_box(a,b,width/2,axis),
                          inner=segment_box(a,b,width/2-wall,axis)))
    visited=set();todo=[next(iter(nodes))]
    while todo:
        u=todo.pop()
        if u in visited:continue
        visited.add(u);todo.extend(links[u])
    if visited!=set(nodes):raise ValueError("Disconnected duct network")
    for i,row in enumerate(edges):
        for other in edges[:i]:
            if overlap(row["outer"],other["outer"]) and not set(row["nodes"])&set(other["nodes"]):
                raise ValueError("Unconnected duct edges intersect")
    for u,neighbors in links.items():
        directions=[]
        for v in neighbors:
            d=tuple(round((b-a)/math.dist(nodes[u],nodes[v]),6) for a,b in zip(nodes[u],nodes[v]))
            if d in directions:raise ValueError("Duplicate outgoing direction at duct junction")
            directions.append(d)
    outer=[r["outer"] for r in edges]
    inner=[r["inner"] for r in edges]
    for u,p in nodes.items():
        if len(links[u])>1:
            outer.append(cube(p,width/2));inner.append(cube(p,width/2-wall))
    # Closed equipment plenum at a leaf. The connected duct reaches the
    # center of the box; the common lumen cuts a genuine inlet in its wall.
    plenum_nodes=set()
    for eq in spec.get("plenums",[]):
        if set(eq)-{"node","size"}:raise ValueError("Unknown plenum option")
        u=eq["node"];size=eq["size"]
        if u in plenum_nodes or u not in nodes or len(links[u])!=1 or len(size)!=3 or not all(math.isfinite(v) and width+.04<=v<=1.5 for v in size):
            raise ValueError("Invalid equipment plenum")
        plenum_nodes.add(u)
        p=nodes[u]
        g=tuple(round(v,7) for v in (*[p[i]-size[i]/2 for i in range(3)],*[p[i]+size[i]/2 for i in range(3)]))
        if any(overlap(g,row["outer"]) and u not in row["nodes"] for row in edges):
            raise ValueError("Plenum intersects unrelated duct")
        outer.append(g);inner.append(tuple(round(v,7) for v in (*[g[i]+wall for i in range(3)],*[g[i+3]-wall for i in range(3)])))
    terminal_nodes=set()
    for term in spec.get("terminals",[]):
        if set(term)-{"node","level","zone","size"}:raise ValueError("Unknown terminal option")
        u=term["node"];size=term.get("size",.42)
        if u in terminal_nodes or u in plenum_nodes or u not in nodes or len(links[u])!=1 or not math.isfinite(size) or not width+.08<=size<=.85:
            raise ValueError("Invalid terminal leaf")
        v=nodes[links[u][0]];p=nodes[u]
        if v[:2]!=p[:2] or v[2]<=p[2]:raise ValueError("Terminal requires downward vertical duct")
        terminal_nodes.add(u)
    heights=sorted(set([round(float(v),7) for v in breaks]+[v for q in outer+inner for v in (q[2],q[5])]))
    sections=[]
    def section(rows,z):
        return union(box(q[0],q[1],q[3],q[4]) for q in rows if q[2]<z<q[5])
    for a,b in zip(heights,heights[1:]):
        if b-a<GRID:continue
        g=section(outer,(a+b)/2)
        if g.is_empty:continue
        cavity=section(inner,(a+b)/2)
        if cavity.difference(g).area>1e-7:raise ValueError("Duct lumen leaves outer shell")
        sections.append(dict(lo=a,hi=b,outer=g,inner=cavity,shell=diff(g,cavity)))
    return dict(nodes=nodes,edges=edges,links=links,sections=sections,width=width,wall=wall,
                junctions=sum(len(n)>2 for n in links.values()),risers=sum(r["axis"]==2 for r in edges))

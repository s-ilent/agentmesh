"""Metric planar profiles using Shapely 2.1, with holes and solid extrusion.

Host-side only. Operations retain real apertures; offset may return multiple
polygons. No claim to a straight-skeleton or general roof solver.
"""
import numpy as np
from shapely.geometry import Polygon
from shapely import constrained_delaunay_triangles
from shapely.ops import unary_union

def polygon(outer,holes=()):
    p=Polygon(outer,holes)
    if not p.is_valid or p.is_empty or p.area<=0:raise ValueError("Invalid planar outline")
    if not np.isfinite(np.asarray(p.bounds)).all():raise ValueError("Nonfinite outline")
    return p

def offset(region,distance_m,*,join="mitre",mitre_limit=3.):
    if not np.isfinite(distance_m) or not np.isfinite(mitre_limit) or mitre_limit<=0:raise ValueError("Invalid offset")
    q=region.buffer(distance_m,join_style=join,mitre_limit=mitre_limit)
    if q.is_empty or not q.is_valid:raise ValueError("Offset collapses or invalidates outline")
    return q

def extrude(region,depth_m,*,z_m=0.):
    """Closed prism from one Polygon with arbitrary holes. Caps use existing
    constrained Delaunay triangulation; side vertices share exact keys."""
    if region.geom_type!="Polygon" or not region.is_valid or not np.isfinite(depth_m+z_m) or depth_m<=0:raise ValueError("Expected one valid polygon and positive depth")
    verts=[];faces=[];index={}
    def key(p,z):
        q=(float(p[0]),float(p[1]),float(z))
        if q not in index:index[q]=len(verts);verts.append(q)
        return index[q]
    lo=z_m-depth_m/2;hi=z_m+depth_m/2
    tris=list(constrained_delaunay_triangles(region).geoms)
    if abs(sum(t.area for t in tris)-region.area)>max(1e-14,region.area*1e-10):raise ValueError("Cap area mismatch")
    for t in tris:
        q=np.asarray(t.exterior.coords)[:3]
        if np.linalg.det(q[1:]-q[:1])<0:q=q[::-1]
        faces.append([key(p,hi) for p in q]);faces.append([key(p,lo) for p in q[::-1]])
    from shapely.geometry.polygon import orient
    oriented=orient(region,sign=1)
    for ring in (oriented.exterior,*oriented.interiors):
        p=list(ring.coords)
        for a,b in zip(p,p[1:]):
            i,j,k,l=key(a,lo),key(b,lo),key(b,hi),key(a,hi)
            faces.extend([[i,j,k],[i,k,l]])
    import trimesh
    mesh=trimesh.Trimesh(vertices=verts,faces=faces,process=False)
    expected=region.area*depth_m
    if not mesh.is_watertight or not mesh.is_winding_consistent or abs(mesh.volume-expected)>max(1e-12,expected*1e-8):raise ValueError("Invalid extrusion")
    return dict(schema=1,units="m",vertices=mesh.vertices.tolist(),faces=mesh.faces.tolist(),
                area_m2=region.area,volume_m3=float(mesh.volume),triangle_count=len(mesh.faces))


def indexed_mesh_section(mesh,height):
    """Slice a welded indexed triangle mesh at a nonvertex elevation.

    Compute each crossing edge once, before rounding. This avoids broken
    contour chains from independently rounded face intersections. Return
    None only when the plane contains a vertex; callers handling those
    degeneracies may use an explicit vertex-plane slicer.
    """
    import shapely as sh
    from shapely.geometry import LineString,Polygon
    from shapely.ops import polygonize_full
    v=np.asarray(mesh.vertices);dz=v[:,2]-height
    if np.any(np.abs(dz)<1e-9):return None
    faces=np.asarray(mesh.faces)
    crossing=faces[np.any(dz[faces]>0,axis=1)&np.any(dz[faces]<0,axis=1)]
    if not len(crossing):return Polygon()
    edges=np.sort(crossing[:,[(0,1),(1,2),(2,0)]],axis=2)
    hit=(dz[edges[:,:,0]]>0)!=(dz[edges[:,:,1]]>0)
    if not np.all(hit.sum(axis=1)==2):raise ValueError("Invalid triangle slice")
    pairs=edges[hit].reshape(-1,2,2)
    uniq,idx=np.unique(pairs.reshape(-1,2),axis=0,return_inverse=True)
    a,b=v[uniq[:,0]],v[uniq[:,1]]
    q=a[:,:2]+(b[:,:2]-a[:,:2])*((height-a[:,2])/(b[:,2]-a[:,2]))[:,None]
    segments=q[idx.reshape(-1,2)]
    # A closed manifold sliced away from its vertices yields closed
    # contours. Fail explicitly rather than silently dropping open chains.
    polys,cuts,dangles,invalid=polygonize_full([LineString(s) for s in segments])
    if cuts.length+dangles.length+invalid.length>1e-6:
        raise ValueError("Indexed mesh section has unclosed contours")
    out=[]
    for p in polys.geoms:
        pt=p.representative_point();x,y=pt.x,pt.y
        a,b=segments[:,0],segments[:,1]
        mask=(a[:,1]>y)!=(b[:,1]>y)
        A,B=a[mask],b[mask]
        n=np.count_nonzero(x<A[:,0]+(y-A[:,1])*(B[:,0]-A[:,0])/(B[:,1]-A[:,1]))
        if n%2:out.append(p)
    return sh.union_all(out,grid_size=1e-7)


def grid_offsets(station,depth,bevel,seat_depth=0.,rebate=0.):
    """Outside bevel and inside glazing rebate offsets at a depth station."""
    q=abs(station)
    outer=max(0.,q-(depth/2-bevel))
    lip=rebate*min(1.,max(0.,(q-seat_depth/2-.001)/.002)) if rebate else 0.
    return outer,outer-lip


def rectangular_grid_extrusion(region,depth,bevel=0.,*,seat_depth=0.,rebate=0.):
    """Welded rectangular perimeter and rectangular openings with face bevels.

    Preserve the section at the glazing seat; the front/back faces inset
    by the bevel. Unlike beveling individual bars, no internal faces or
    creases are created at T/X junctions. All caps and sides share indices.
    """
    import shapely as sh
    from shapely.geometry import box
    from agentmesh.curves import connected_triangle_shell
    import trimesh as tm
    if not np.isfinite(depth+bevel) or depth<=0 or not 0<=bevel<depth/2:
        raise ValueError("Invalid frame extrusion dimensions")
    if not np.isfinite(seat_depth+rebate) or rebate<0 or (rebate and not 0<seat_depth<depth-.008):
        raise ValueError("Invalid glazing rebate")
    if region.geom_type!="Polygon" or not region.is_valid:
        raise ValueError("Grid must be a connected planar section")
    region=sh.orient_polygons(region.simplify(0))
    def rectangle(ring):
        p=Polygon(ring);bounds=p.bounds
        if p.symmetric_difference(box(*bounds)).area>1e-10:
            raise ValueError("Expected rectangular grid openings and perimeter")
        return bounds
    outer=rectangle(region.exterior);holes=[rectangle(h) for h in region.interiors]
    def section(inset,opening):
        x,y,X,Y=outer
        o=box(x+inset,y+inset,X-inset,Y-inset)
        hs=[box(x-opening,y-opening,X+opening,Y+opening) for x,y,X,Y in holes]
        p=Polygon(o.exterior.coords,[q.exterior.coords for q in hs])
        if not p.is_valid or p.area<=0:
            raise ValueError("Frame bevel consumes a junction")
        return sh.orient_polygons(p)
    if bevel==0 and rebate==0:return extrude(region,depth)
    # Exact analytic rectangle coordinates give matching rings without
    # trying to pair arbitrarily ordered offset polygon vertices.
    def rings(inset,opening):
        x,y,X,Y=outer
        result=[[(x+inset,y+inset),(X-inset,y+inset),(X-inset,Y-inset),(x+inset,Y-inset)]]
        for x,y,X,Y in holes:
            result.append([(x-opening,y-opening),(x-opening,Y+opening),(X+opening,Y+opening),(X+opening,y-opening)])
        return result
    stations={-depth/2,-depth/2+bevel,depth/2-bevel,depth/2}
    if rebate:
        stations.update(sign*(seat_depth/2+d) for sign in (-1,1) for d in (.001,.003))
    layers=[(q,*grid_offsets(q,depth,bevel,seat_depth,rebate)) for q in sorted(stations)]
    for _,o,i in layers:section(o,i)
    cap=section(*layers[-1][1:])
    vertices=[];index={};faces=[]
    def key(xy,z):
        v=(*map(float,xy),float(z))
        if v not in index:index[v]=len(vertices);vertices.append(v)
        return index[v]
    for (z,c,i),(Z,C,I) in zip(layers,layers[1:]):
        for a,b in zip(rings(c,i),rings(C,I)):
            for i in range(4):
                j=(i+1)%4
                u,v,w,k=key(a[i],z),key(a[j],z),key(b[j],Z),key(b[i],Z)
                faces.extend(((u,v,w),(u,w,k)))
    for tri in constrained_delaunay_triangles(cap).geoms:
        q=list(sh.orient_polygons(tri).exterior.coords)[:3]
        faces.extend((tuple(key(v,depth/2) for v in q),
                      tuple(key(v,-depth/2) for v in q[::-1])))
    mesh=tm.Trimesh(vertices,faces,process=False)
    if not mesh.is_watertight or not mesh.is_winding_consistent or mesh.volume<=0 or not connected_triangle_shell(mesh.faces):
        raise ValueError("Invalid welded bevelled frame")
    return dict(vertices=mesh.vertices.tolist(),faces=mesh.faces.tolist(),volume_m3=float(mesh.volume),
                area_m2=region.area,triangle_count=len(mesh.faces))

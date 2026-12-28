"""Equal-pitch roofs over convex planar polygons, in metres.

The roof is the lower envelope of inward edge-distance planes. For a
convex polygon this is the equal-speed wavefront roof. Concave footprints
are rejected, not replaced by their hull.
"""
import numpy as np
from shapely.geometry import Polygon
from shapely.geometry.polygon import orient
from shapely import constrained_delaunay_triangles

def convex_roof(outline,pitch_deg,*,base_z=0.):
    import trimesh
    p=Polygon(outline)
    if not p.is_valid or p.is_empty or p.area<=0 or p.interiors or not p.equals(p.convex_hull):
        raise ValueError("Expected convex outline")
    if not np.isfinite(pitch_deg+base_z) or not 0<pitch_deg<89:raise ValueError("Invalid roof pitch")
    p=orient(p.simplify(0,preserve_topology=True),sign=1)
    q=np.asarray(p.exterior.coords)[:-1];origin=q.mean(0);q=q-origin
    edge=np.roll(q,-1,axis=0)-q
    n=np.c_[-edge[:,1],edge[:,0]]/np.linalg.norm(edge,axis=1)[:,None]
    c=-np.einsum("ij,ij->i",n,q)
    slope=np.tan(np.deg2rad(pitch_deg));scale=max(np.ptp(q,axis=0));tol=scale*1e-10
    def clip(poly,a,b):
        out=[]
        for x,y in zip(poly,np.roll(poly,-1,axis=0)):
            d0=x@a+b;d1=y@a+b
            inside=d0<=tol;other=d1<=tol
            if inside:out.append(x)
            if inside!=other:out.append(x+(y-x)*d0/(d0-d1))
        clean=[]
        for x in out:
            if not clean or np.linalg.norm(x-clean[-1])>tol:clean.append(x)
        if len(clean)>1 and np.linalg.norm(clean[0]-clean[-1])<=tol:clean.pop()
        return np.asarray(clean)
    # Every cell is one roof plane's minimum-height region.
    cells=[]
    for i in range(len(q)):
        cell=q.copy()
        for j in range(len(q)):
            if i!=j:
                cell=clip(cell,n[i]-n[j],c[i]-c[j])
                if len(cell)<3:break
        if len(cell)<3:raise ValueError("Collapsed roof face")
        cells.append(cell)
    verts=[];faces=[]
    def add(x,z):
        v=np.r_[x+origin,z]
        for i,t in enumerate(verts):
            if np.linalg.norm(v-t)<=tol*8:return i
        verts.append(v);return len(verts)-1
    for cell in cells:
        poly=Polygon(cell)
        for tri in constrained_delaunay_triangles(poly).geoms:
            a=np.asarray(tri.exterior.coords)[:3]
            if np.linalg.det(a[1:]-a[:1])<0:a=a[::-1]
            faces.append([add(x,base_z+slope*max(0.,float(np.min(n@x+c)))) for x in a])
    # Bottom triangulation over full footprint.
    for tri in constrained_delaunay_triangles(Polygon(q)).geoms:
        a=np.asarray(tri.exterior.coords)[:3]
        if np.linalg.det(a[1:]-a[:1])>0:a=a[::-1]
        faces.append([add(x,base_z) for x in a])
    mesh=trimesh.Trimesh(vertices=verts,faces=faces,process=False)
    from shapely.ops import unary_union
    union=unary_union([Polygon(cell) for cell in cells])
    err=union.symmetric_difference(Polygon(q)).area
    if err>scale**2*1e-8 or not mesh.is_watertight or not mesh.is_winding_consistent or mesh.volume<=0 or not mesh.nondegenerate_faces().all():
        raise ValueError("Roof partition or closed-solid gate failed")
    return dict(schema=1,units="m",vertices=mesh.vertices.tolist(),faces=mesh.faces.tolist(),
        pitch_deg=pitch_deg,plane_count=len(cells),height_m=float(mesh.vertices[:,2].max()-base_z),
        volume_m3=float(mesh.volume),footprint_error_m2=float(err),triangle_count=len(faces))

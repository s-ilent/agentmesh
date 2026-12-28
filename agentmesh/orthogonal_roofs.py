"""Equal-pitch inward wavefront roof for orthogonal polygons, including holes.

For axis-aligned edge segments, erosion by an axis-aligned square gives
the equal-speed orthogonal inward offset. The arrival time is the minimum
L-infinity distance to the boundary segments. Partition the chart by all
affine comparison lines, then construct a closed piecewise-planar roof.
This restricted solver is NOT a general straight-skeleton implementation.
"""
import numpy as np
from shapely.geometry import Polygon,LineString
from shapely.ops import unary_union,polygonize
from shapely import constrained_delaunay_triangles,set_precision,union_all
from shapely.geometry.polygon import orient

def build(outline,*,holes=(),pitch_deg=30.,base_z=0.,max_lines=300,max_cells=2000,tolerance_m=1e-8):
    import trimesh
    p=Polygon(outline,holes)
    if not p.is_valid or p.is_empty or p.area<=0:raise ValueError("Expected valid orthogonal footprint")
    if not np.isfinite(pitch_deg+base_z+tolerance_m) or not 0<pitch_deg<89 or tolerance_m<=0 or any(type(x) is not int or x<1 for x in (max_lines,max_cells)):
        raise ValueError("Invalid roof limits")
    p=orient(p.simplify(0,preserve_topology=True),sign=1)
    origin=np.asarray(p.bounds[:2]);scale=max(np.ptp(np.asarray(p.exterior.coords),axis=0));eps=tolerance_m/scale
    if not 1e-12<=eps<=1e-4:raise ValueError("Tolerance outside supported relative scale")
    from shapely.affinity import translate,scale as rescale
    p=rescale(translate(p,*(-origin)),xfact=1/scale,yfact=1/scale,origin=(0,0))
    original=p
    for ring in (original.exterior,*original.interiors):
        edges=np.diff(np.asarray(ring.coords),axis=0)
        if np.any((edges[:,0]!=0)&(edges[:,1]!=0)):raise ValueError("Nonorthogonal footprint")
    p=set_precision(p,eps*.1)
    precision_error=float(original.symmetric_difference(p).area*scale**2)
    if p.geom_type!="Polygon" or len(p.interiors)!=len(original.interiors) or precision_error>tolerance_m*scale:
        raise ValueError("Roof precision grid changed footprint topology or area")
    aff=[];segments=[]
    for ring in (p.exterior,*p.interiors):
        for a,b in zip(np.asarray(ring.coords)[:-1],np.asarray(ring.coords)[1:]):
            if a[0]==b[0]:
                forms=[(1,0,-a[0]),(-1,0,a[0]),(0,-1,min(a[1],b[1])),(0,1,-max(a[1],b[1])),(0,0,0)]
            elif a[1]==b[1]:
                forms=[(0,1,-a[1]),(0,-1,a[1]),(-1,0,min(a[0],b[0])),(1,0,-max(a[0],b[0])),(0,0,0)]
            else:raise ValueError("Nonorthogonal footprint")
            ids=[]
            for x in forms:
                if x not in aff:aff.append(x)
                ids.append(aff.index(x))
            segments.append(ids)
    aff=np.asarray(aff,float);segments=np.asarray(segments)
    def arrival(x):
        x=np.asarray(x,float)
        v=x@aff[:,:2].T+aff[:,2]
        return np.min(np.max(v[...,segments],axis=-1),axis=-1)
    # Every comparison plane intersection is a line. Noding them together
    # ensures shared subdivision edges across all roof regions.
    lines={};bounds=np.asarray(p.bounds).reshape(2,2)
    corners=np.array([[x,y] for x in bounds[:,0] for y in bounds[:,1]])
    for i in range(len(aff)):
        for j in range(i):
            a=aff[i]-aff[j];norm=np.linalg.norm(a[:2])
            if norm==0:continue
            a=a/norm
            if a[np.argmax(abs(a[:2]))]<0:a=-a
            values=corners@a[:2]+a[2]
            if values.min()>=-eps or values.max()<=eps:continue
            key=tuple(np.rint(a/(eps*.01)).astype(np.int64))
            lines[key]=a
    if len(lines)>max_lines:raise ValueError("Roof arrangement line budget exceeded")
    network=[p.boundary]
    for a in lines.values():
        c=-a[:2]*a[2];d=np.array([-a[1],a[0]])
        network.append(LineString([c-4*d,c+4*d]).intersection(p))
    regions=[q for q in polygonize(union_all(network,grid_size=eps*.1)) if p.covers(q.representative_point()) and q.area>eps**2]
    if not regions or len(regions)>max_cells:raise ValueError("Roof cell budget exceeded")
    union=unary_union(regions)
    if union.symmetric_difference(p).area>max(eps*10,p.area*1e-9) or abs(sum(q.area for q in regions)-p.area)>max(eps*10,p.area*1e-9):
        raise ValueError("Roof arrangement footprint mismatch")
    slope=np.tan(np.deg2rad(pitch_deg));verts=[];index={};top=[];bottom=[];planes=set()
    def vertex(x,z):
        if abs(z)<eps:z=0.
        q=np.r_[x,z];key=tuple(np.rint(q/(eps*.1)).astype(np.int64))
        if key not in index:index[key]=len(verts);verts.append(q)
        return index[key]
    for cell in regions:
        x=np.asarray(cell.representative_point().coords[0])
        vv=aff[:,:2]@x+aff[:,2];seg=segments[np.argmin(np.max(vv[segments],axis=1))]
        a=aff[seg[np.argmax(vv[seg])]]
        if abs(np.linalg.norm(a[:2])-1)>1e-12:raise ValueError("Roof region has no sloped plane")
        planes.add(tuple(a))
        for tri in constrained_delaunay_triangles(cell).geoms:
            xy=np.asarray(tri.exterior.coords)[:3]
            if np.linalg.det(xy[1:]-xy[:1])<0:xy=xy[::-1]
            z=arrival(xy)
            if np.any(z<-eps) or np.max(abs(z-(xy@a[:2]+a[2])))>eps*10:raise ValueError("Roof affine arrival mismatch")
            cap=[vertex(x,float(h*slope)) for x,h in zip(xy,z)]
            floor=[vertex(x,0.) for x in xy]
            if len(set(cap))!=3 or len(set(floor))!=3 or set(cap)==set(floor):raise ValueError("Collapsed roof face")
            top.append(cap);bottom.append(floor[::-1])
    v=np.asarray(verts);faces=np.asarray(top+bottom)
    v=v*scale+np.r_[origin,base_z]
    m=trimesh.Trimesh(vertices=v,faces=faces,process=False)
    if not m.is_watertight or not m.is_winding_consistent or m.volume<=0 or not m.nondegenerate_faces().all():raise ValueError("Roof solid failed closed topology")
    # Independent horizontal section check against mitred inward offsets.
    # For each sample height, clip the sloped triangles by that height.
    # Compare projected section union to the inward orthogonal offset.
    section_errors=[]
    max_h=float(v[:,2].max()-base_z)
    for fraction in (.1,.25,.5,.75,.9):
        level=max_h*fraction
        patches=[]
        for t in v[np.asarray(top)]:
            pts=[];h=t[:,2]-base_z-level
            for i,j in zip(range(3),(1,2,0)):
                if h[i]>=0:pts.append(t[i,:2])
                if (h[i]>=0)!=(h[j]>=0):pts.append(t[i,:2]+(t[j,:2]-t[i,:2])*h[i]/(h[i]-h[j]))
            if len(pts)>=3:
                poly=Polygon(pts)
                if poly.area>tolerance_m**2:patches.append(poly)
        actual=union_all(patches,grid_size=tolerance_m*.1)
        expected=Polygon(outline,holes).buffer(-level/slope,join_style="mitre")
        section_errors.append(float(actual.symmetric_difference(expected).area))
    if max(section_errors)>max(tolerance_m*scale*30,Polygon(outline,holes).area*1e-8):raise ValueError("Roof inward offset section audit failed")
    return dict(schema=1,units="m",vertices=v.tolist(),faces=faces.tolist(),triangle_count=len(faces),volume_m3=float(m.volume),
                ridge_height_m=max_h,roof_planes=len(planes),arrangement_cells=len(regions),arrangement_lines=len(lines),
                footprint_error_m2=float(union.symmetric_difference(original).area*scale**2),precision_snap_error_m2=precision_error,section_errors_m2=section_errors,
                max_section_error_m2=max(section_errors),orthogonal_only=True)

"""Host-side surface-conforming motifs on a single authored UV chart.

Clips repeated planar motifs to each carrier triangle, then maps cap
triangles barycentrically. Creates closed, separate relief tiles with
continuous offsets along interpolated carrier vertex normals. UV spacing
is authored chart-space, NOT constant metric spacing on arbitrary surfaces.
"""
import numpy as np
from collections import defaultdict
from shapely.geometry import Polygon,LineString,box
from shapely.affinity import scale,translate
from shapely.ops import unary_union
from shapely import constrained_delaunay_triangles

def _validate(p,f,u):
    p,f,u=np.asarray(p,float),np.asarray(f),np.asarray(u,float)
    if p.ndim!=2 or p.shape[1]!=3 or not np.isfinite(p).all() or f.ndim!=2 or f.shape[1]!=3 or f.dtype.kind not in "iu" or not len(f) or np.any(f<0) or np.any(f>=len(p)) or u.shape!=(len(p),2) or not np.isfinite(u).all():
        raise ValueError("Expected triangulated carrier with continuous vertex UVs")
    q=p[f];n=np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0]);length=np.linalg.norm(n,axis=1)
    if np.any(length<=1e-15):raise ValueError("Degenerate carrier triangle")
    tri=u[f];a=np.linalg.det(tri[:,1:]-tri[:,:1])
    if np.any(a<=1e-14):raise ValueError("Expected positive, nondegenerate carrier UV triangles")
    polys=[Polygon(t) for t in tri];domain=unary_union(polys)
    if domain.geom_type!="Polygon" or not domain.is_valid or abs(a.sum()/2-domain.area)>max(1e-13,domain.area*1e-10):raise ValueError("UV chart must be connected and nonoverlapping")
    # Explicit vertex continuity required. Disallow duplicated UV vertices,
    # otherwise shared UV edges can represent disconnected physical sheets.
    if len(np.unique(u,axis=0))!=len(u):raise ValueError("Duplicate carrier UV vertices; weld chart or separate sheets")
    edges=defaultdict(list)
    for i,t in enumerate(f):
        for x,y in zip(t,np.roll(t,-1)):edges[tuple(sorted((int(x),int(y))))].append(i)
    if any(len(v)>2 for v in edges.values()):raise ValueError("Nonmanifold carrier edges")
    for e,ids in edges.items():
        if len(ids)==2 and n[ids[0]]@n[ids[1]]<=0:raise ValueError("Carrier fold exceeds 90 degrees")
    vn=np.zeros_like(p)
    for i in range(3):np.add.at(vn,f[:,i],n)
    ln=np.linalg.norm(vn,axis=1)
    if np.any(ln<=1e-15):raise ValueError("Unused or invalid carrier vertex")
    return p,f,u,vn/ln[:,None],polys,domain

def generate(vertices_m,faces,uv,*,pitch_uv=(.2,.2),gap_uv=(.01,.01),motif=None,height_m=.003,offset_m=0.,origin_uv=(0.,0.),boundary="clip",max_tiles=1000):
    """Return independent closed tile meshes + metric/UV audit report.

    motif: polygon outer/holes normalized to [0,1]^2. 'clip' retains
    trimmed boundary pieces; 'full' keeps only motifs wholly on chart.
    No global curved-surface collision/clearance certificate. Keep height
    small relative to carrier curvature and inspect output.
    """
    import trimesh
    from shapely.strtree import STRtree
    p,f,u,n,polys,domain=_validate(vertices_m,faces,uv)
    pitch,gap,origin=map(lambda x:np.asarray(x,float),(pitch_uv,gap_uv,origin_uv))
    if any(x.shape!=(2,) or not np.isfinite(x).all() for x in (pitch,gap,origin)) or np.any(pitch<=0) or np.any(gap<0) or np.any(gap>=pitch):
        raise ValueError("Invalid tile pitch or gap")
    if not np.isfinite(height_m+offset_m) or height_m<=0 or offset_m<0 or boundary not in ("clip","full") or type(max_tiles) is not int or max_tiles<1:raise ValueError("Invalid tile relief parameters")
    shape=box(0,0,1,1) if motif is None else Polygon(motif["outer"],motif.get("holes",[]))
    if shape.is_empty or not shape.is_valid or shape.area<=0 or not box(0,0,1,1).covers(shape):raise ValueError("Invalid normalized motif")
    shape=scale(shape,xfact=pitch[0]-gap[0],yfact=pitch[1]-gap[1],origin=(0,0))
    bounds=np.asarray(domain.bounds).reshape(2,2)
    lo=np.floor((bounds[0]-origin)/pitch).astype(int);hi=np.ceil((bounds[1]-origin)/pitch).astype(int)
    if np.prod(hi-lo,dtype=object)>max_tiles:raise ValueError("Tile grid exceeds budget")
    tree=STRtree(polys);out=[];uv_area=0.;expected_area=0.
    eps=max(1e-12,np.ptp(u,axis=0).max()*1e-10)
    uvtri=u[f]
    def components(g):
        if g.geom_type=="Polygon":return [g]
        if hasattr(g,"geoms"):return [p for x in g.geoms for p in components(x)]
        return []
    for i in range(lo[0],hi[0]):
        for j in range(lo[1],hi[1]):
            start=origin+pitch*[i,j]+gap/2
            tile=translate(shape,*start)
            if boundary=="full" and not domain.covers(tile):continue
            clipped=domain.intersection(tile)
            for part in components(clipped):
                if part.area<=eps**2:continue
                expected_area+=part.area
                coords=[];pos=[];norm=[];ids={};cap=[]
                def vertex(x,k):
                    key=tuple(np.rint(np.asarray(x)/eps).astype(np.int64))
                    t=uvtri[k];w=np.linalg.solve((t[1:]-t[0]).T,np.asarray(x)-t[0]);w=np.r_[1-w.sum(),w]
                    if w.min()<-1e-7 or w.max()>1+1e-7:raise ValueError("Clipping left carrier triangle")
                    q=w@p[f[k]];nn=w@n[f[k]];nn/=np.linalg.norm(nn)
                    if key in ids:
                        z=ids[key]
                        if np.linalg.norm(q-pos[z])>1e-8 or np.linalg.norm(nn-norm[z])>1e-6:raise ValueError("Discontinuous carrier mapping")
                        return z
                    z=len(pos);ids[key]=z;coords.append(np.asarray(x));pos.append(q);norm.append(nn);return z
                for k in sorted(map(int,tree.query(part,predicate="intersects"))):
                    for piece in components(part.intersection(polys[k])):
                        if piece.area<=eps**2:continue
                        for t in constrained_delaunay_triangles(piece).geoms:
                            xy=np.asarray(t.exterior.coords)[:3]
                            if np.linalg.det(xy[1:]-xy[:1])<0:xy=xy[::-1]
                            cap.append([vertex(x,k) for x in xy])
                if not cap:raise ValueError("Missing tile cap")
                coords=np.asarray(coords);pos=np.asarray(pos);norm=np.asarray(norm);cap=np.asarray(cap,int)
                cap_uv=coords[cap]
                area=np.linalg.det(cap_uv[:,1:]-cap_uv[:,:1])/2
                if np.any(area<=eps**2) or abs(area.sum()-part.area)>max(1e-12,part.area*1e-8):raise ValueError("Tile cap area mismatch")
                edges=defaultdict(list)
                for t in cap:
                    for a,b in zip(t,np.roll(t,-1)):edges[tuple(sorted((int(a),int(b))))].append((int(a),int(b)))
                if any(len(v)>2 or len(v)==2 and v[0]!=v[1][::-1] for v in edges.values()):raise ValueError("Inconsistent tile cap topology")
                boundary_edges=[v[0] for v in edges.values() if len(v)==1]
                # Reject T-junctions left inside the tile by independent
                # intersection operations, instead of extruding false walls.
                band=part.boundary.buffer(eps*8)
                if any(not band.covers(LineString(coords[[a,b]])) for a,b in boundary_edges):raise ValueError("Nonconforming internal cap edge")
                size=len(pos);bottom=pos+offset_m*norm;top=pos+(offset_m+height_m)*norm
                for layer in (bottom,top):
                    t=layer[cap];normal=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])
                    if np.any(np.einsum("ij,ij->i",normal,norm[cap].mean(1))<=1e-16):raise ValueError("Offset cap folded or collapsed")
                v=np.r_[bottom,top];ff=cap[:,::-1].tolist()+(cap+size).tolist()
                for a,b in boundary_edges:ff.extend([[a,b,b+size],[a,b+size,a+size]])
                m=trimesh.Trimesh(vertices=v,faces=ff,process=False)
                if not m.is_watertight or not m.is_winding_consistent or m.volume<=0 or not m.nondegenerate_faces().all():raise ValueError("Tile solid failed manifold check")
                uv_area+=float(area.sum())
                out.append(dict(schema=1,units="m",vertices=v.tolist(),faces=ff,grid=[int(i),int(j)],uv_area=float(area.sum()),volume_m3=float(m.volume),triangle_count=len(ff)))
    if not out or abs(uv_area-expected_area)>max(1e-12,expected_area*1e-8):raise ValueError("No tiles or total UV area mismatch")
    return out,dict(tiles=len(out),triangles=sum(t["triangle_count"] for t in out),covered_uv_area=uv_area,
        expected_uv_area=expected_area,carrier_uv_area=float(domain.area),uv_area_error=uv_area-expected_area,
        volume_m3=sum(t["volume_m3"] for t in out),closed_winding_checked=True,
        global_intersection_certified=False,spacing_is_metric=False)

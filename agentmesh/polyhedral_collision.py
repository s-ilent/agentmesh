"""Bounded polyhedral convex partition using SciPy/Qhull.

Split the source convex hull by every distinct source triangle plane.
Classify arrangement cells by oriented solid angle. Verify the boundary
of the resulting union per plane with Shapely, independently of volume.
Intended for low-complexity polyhedra, not dense curved meshes.
All coordinates are metres. No exact-arithmetic robustness claim.
"""
import numpy as np
from scipy.spatial import ConvexHull, QhullError
from collections import defaultdict
from shapely.geometry import Polygon
from shapely.ops import unary_union

def decompose(vertices,faces,*,max_planes=48,max_cells=512,max_hulls=64,tolerance_m=1e-8,merge=True):
    import trimesh
    p=np.asarray(vertices,float);f=np.asarray(faces)
    if p.ndim!=2 or p.shape[1]!=3 or not np.isfinite(p).all() or f.ndim!=2 or f.shape[1]!=3 or f.dtype.kind not in "iu" or not len(f) or np.any(f<0) or np.any(f>=len(p)):
        raise ValueError("Invalid triangle mesh")
    if any(type(x) is not int or x<1 for x in (max_planes,max_cells,max_hulls)) or not np.isfinite(tolerance_m) or tolerance_m<=0:
        raise ValueError("Invalid partition limits")
    mesh=trimesh.Trimesh(vertices=p,faces=f,process=False)
    if not mesh.is_watertight or not mesh.is_winding_consistent or mesh.volume<=0 or not mesh.nondegenerate_faces().all():
        raise ValueError("Expected closed outward solid")
    origin=p.mean(0);scale=float(np.ptp(p,axis=0).max());q=(p-origin)/scale
    eps=tolerance_m/scale
    if not 1e-12<=eps<=1e-4:raise ValueError("Tolerance outside supported relative scale")
    t=q[f];raw=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]);n=raw/np.linalg.norm(raw,axis=1)[:,None]
    planes=[];source=defaultdict(list)
    def basis(no):
        a=np.eye(3)[np.argmin(abs(no))];a=np.cross(no,a);a/=np.linalg.norm(a)
        return np.stack([a,np.cross(no,a)],axis=1)
    def plane_id(no,d,create=False):
        for i,(v,w) in enumerate(planes):
            if np.linalg.norm(v-no)<=eps*2 and abs(w-d)<=eps*2:return i,1
            if np.linalg.norm(v+no)<=eps*2 and abs(w+d)<=eps*2:return i,-1
        sign=1 if no[np.flatnonzero(abs(no)>eps*2)[0]]>0 else -1
        a,b=no*sign,d*sign
        if not create:raise ValueError("Unexpected exterior plane")
        planes.append((a,b));return len(planes)-1,sign
    for tri,no in zip(t,n):
        i,s=plane_id(no,float(-no@tri[0]),True)
        source[(i,s)].append(tri)
    if len(planes)>max_planes:raise ValueError("Support plane budget exceeded")
    def hull(points):
        points=np.asarray(points,float)
        # Only merge nearly identical generated vertices. Every resulting
        # support plane and exterior area is independently audited below.
        _,ix=np.unique(np.rint(points/(eps*.1)).astype(np.int64),axis=0,return_index=True)
        points=points[np.sort(ix)]
        if len(points)<4 or np.linalg.matrix_rank(points-points.mean(0),tol=eps*.1)<3:raise ValueError("Collapsed partition cell")
        try:h=ConvexHull(points)
        except QhullError as e:raise ValueError("Ill-conditioned convex cell") from e
        if h.volume<=eps**3:raise ValueError("Collapsed partition cell")
        return points,h
    cells=[hull(q)]
    for no,d in planes:
        next_cells=[]
        for v,h in cells:
            dist=v@no+d
            if dist.min()>=-eps or dist.max()<=eps:
                next_cells.append((v,h));continue
            edges={tuple(sorted((int(a),int(b)))) for tri in h.simplices for a,b in zip(tri,np.roll(tri,-1))}
            cross=[]
            for a,b in sorted(edges):
                if dist[a]*dist[b]<0:
                    cross.append(v[a]+(v[b]-v[a])*dist[a]/(dist[a]-dist[b]))
            # Include near-plane points on both sides. Numeric overlap is
            # bounded by tolerance and checked against volume conservation.
            aa=hull(np.concatenate([v[dist<=eps*.1],cross],axis=0))
            bb=hull(np.concatenate([v[dist>=-eps*.1],cross],axis=0))
            if abs(aa[1].volume+bb[1].volume-h.volume)>max(eps*10,h.volume*1e-8):
                raise ValueError("Cell split volume mismatch")
            next_cells.extend([aa,bb])
        cells=next_cells
        if len(cells)>max_cells:raise ValueError("Arrangement cell budget exceeded")
    selected=[]
    def winding(x):
        a,b,c=np.moveaxis(t-x,1,0)
        la,lb,lc=[np.linalg.norm(v,axis=1) for v in (a,b,c)]
        num=np.einsum("ij,ij->i",a,np.cross(b,c))
        den=la*lb*lc+np.einsum("ij,ij->i",a,b)*lc+np.einsum("ij,ij->i",b,c)*la+np.einsum("ij,ij->i",c,a)*lb
        return float(np.arctan2(num,den).sum()/(2*np.pi))
    for v,h in cells:
        w=winding(v[h.vertices].mean(0))
        if abs(w-1)<1e-6:selected.append((v,h))
        elif abs(w)>1e-6:raise ValueError("Ambiguous cell winding")
    if not selected:raise ValueError("No interior convex cells")
    initial_pieces=len(selected)
    if merge and len(selected)<=128:
        while True:
            candidates=[]
            for i,(a,ha) in enumerate(selected):
                ap={plane_id(e[:3],e[3],False) for e in ha.equations}
                for j in range(i+1,len(selected)):
                    b,hb=selected[j]
                    bp={plane_id(e[:3],e[3],False) for e in hb.equations}
                    if not any((k,-sign) in bp for k,sign in ap):continue
                    v,h=hull(np.r_[a[ha.vertices],b[hb.vertices]])
                    total=ha.volume+hb.volume
                    if abs(h.volume-total)<=max(eps**2*10,total*1e-10):
                        try:
                            for e in h.equations:plane_id(e[:3],e[3],False)
                        except ValueError:continue
                        candidates.append((-total,i,j,v,h))
            if not candidates:break
            _,i,j,v,h=min(candidates,key=lambda x:x[:3])
            selected=[p for k,p in enumerate(selected) if k not in (i,j)]+[(v,h)]
    if len(selected)>max_hulls:raise ValueError("Convex hull count outside budget")
    pieces=[];boundary=defaultdict(list);volume=0.
    for v,h in selected:
        # Orient each triangle using Qhull's outward equations. Retain only
        # referenced hull vertices, excluding old interior input points.
        tri=h.simplices.copy()
        for i,face in enumerate(tri):
            a,b,c=v[face]
            if np.cross(b-a,c-a)@h.equations[i,:3]<0:tri[i]=face[::-1]
            no=h.equations[i,:3];d=h.equations[i,3]
            k,s=plane_id(no,d,False);boundary[(k,s)].append(v[tri[i]])
        used=np.unique(tri);mapping=np.full(len(v),-1,int);mapping[used]=np.arange(len(used))
        pv=v[used]*scale+origin;pf=mapping[tri]
        m=trimesh.Trimesh(vertices=pv,faces=pf,process=False)
        if not m.is_watertight or not m.is_winding_consistent or not m.is_convex or m.volume<=0:
            raise ValueError("Invalid convex output")
        volume+=m.volume
        pieces.append(dict(schema=1,units="m",vertices=pv.tolist(),faces=pf.tolist(),volume_m3=float(m.volume),triangle_count=len(pf)))
    # Opposite internal cell faces cancel per supporting plane. Verify both
    # oriented sides against original exterior surface coverage.
    error=0.;overlap=0.;source_overlap=0.
    for i,(no,d) in enumerate(planes):
        frame=basis(no)
        def region(rows):
            polys=[Polygon(t@frame) for t in rows]
            return unary_union(polys),sum(x.area for x in polys)
        plus,ap=region(boundary.get((i,1),[]));minus,am=region(boundary.get((i,-1),[]))
        overlap+=max(0.,ap-plus.area)+max(0.,am-minus.area)
        for sign,a,b in [(1,plus,minus),(-1,minus,plus)]:
            exterior=a.difference(b)
            expected,area_sum=region(source.get((i,sign),[]))
            source_overlap+=max(0.,area_sum-expected.area)
            error+=exterior.symmetric_difference(expected).area
    error*=scale**2;overlap*=scale**2;source_overlap*=scale**2
    if error>max(tolerance_m*scale*20,mesh.area*1e-8) or max(overlap,source_overlap)>max(tolerance_m*scale*20,mesh.area*1e-8):
        raise ValueError("Convex partition boundary audit failed")
    if abs(volume-mesh.volume)>max(tolerance_m*scale**2*20,mesh.volume*1e-8):
        raise ValueError("Convex partition volume mismatch")
    return dict(pieces=pieces,piece_count=len(pieces),unmerged_piece_count=initial_pieces,support_planes=len(planes),arrangement_cells=len(cells),
                source_volume_m3=float(mesh.volume),piece_volume_m3=float(volume),boundary_difference_m2=float(error),
                same_orientation_overlap_m2=float(overlap),source_overlap_m2=float(source_overlap),tolerance_m=tolerance_m,
                bounded_polyhedral_partition=True,coacd=False)

"""Feature-constrained planar patch retopology for triangulated solids.

Only adjacent coplanar faces with identical explicit labels are merged.
All patch-boundary vertices/edges are preserved, including collinear ones.
No nonplanar remeshing, arbitrary attribute transfer, or geometric repair.
"""
from collections import defaultdict
import numpy as np
from shapely.geometry import Polygon
from shapely.ops import unary_union
from shapely import constrained_delaunay_triangles

def simplify(vertices,faces,*,labels=None,plane_tol_m=1e-9,angle_tol_deg=1e-5):
    import trimesh
    p=np.asarray(vertices,float);f=np.asarray(faces)
    if p.ndim!=2 or p.shape[1]!=3 or not np.isfinite(p).all() or f.ndim!=2 or f.shape[1]!=3 or f.dtype.kind not in "iu" or not len(f) or np.any(f<0) or np.any(f>=len(p)):raise ValueError("Invalid triangle mesh")
    if not np.isfinite(plane_tol_m+angle_tol_deg) or plane_tol_m<=0 or not 0<angle_tol_deg<=.01:raise ValueError("Invalid coplanarity tolerance")
    c=np.zeros(len(f),int) if labels is None else np.asarray(labels)
    if c.shape!=(len(f),) or c.dtype.kind not in "iu":raise ValueError("Expected integer face labels")
    source=trimesh.Trimesh(vertices=p,faces=f,process=False)
    if not source.is_watertight or not source.is_winding_consistent or source.volume<=0 or not source.nondegenerate_faces().all():raise ValueError("Expected valid closed outward solid")
    q=p[f];n=np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0]);n/=np.linalg.norm(n,axis=1)[:,None]
    edges=defaultdict(list)
    for i,t in enumerate(f):
        for a,b in zip(t,np.roll(t,-1)):edges[tuple(sorted((int(a),int(b))))].append(i)
    adj=[[] for _ in f]
    cosine=np.cos(np.deg2rad(angle_tol_deg))
    for e,ids in edges.items():
        if len(ids)!=2:raise ValueError("Nonmanifold source edge")
        a,b=ids
        if c[a]==c[b] and n[a]@n[b]>=cosine:adj[a].append(b);adj[b].append(a)
    remaining=set(range(len(f)));groups=[]
    while remaining:
        seed=min(remaining);remaining.remove(seed);stack=[seed];group=[];origin=q[seed,0];normal=n[seed]
        while stack:
            i=stack.pop();group.append(i)
            for j in sorted(adj[i]):
                if j in remaining and n[j]@normal>=cosine and np.max(abs((q[j]-origin)@normal))<=plane_tol_m:
                    remaining.remove(j);stack.append(j)
        groups.append(sorted(group))
    out=[];out_labels=[];records=[];all_boundaries=set()
    for ids in groups:
        counts=defaultdict(int)
        for t in f[ids]:
            for a,b in zip(t,np.roll(t,-1)):counts[tuple(sorted((int(a),int(b))))]+=1
        boundary={e for e,n in counts.items() if n==1}
        all_boundaries.update(boundary)
        if len(ids)==1:
            out.extend(f[ids].tolist());out_labels.extend(c[ids].tolist());continue
        origin=q[ids[0],0];normal=n[ids[0]]
        a=p[f[ids[0],1]]-origin;a/=np.linalg.norm(a);b=np.cross(normal,a)
        xy=(p-origin)@np.column_stack((a,b))
        used=np.unique(f[ids]);index={tuple(xy[j]):int(j) for j in used}
        if len(index)!=len(used):raise ValueError("Coincident planar vertices")
        pieces=[Polygon(xy[t]) for t in f[ids]];region=unary_union(pieces)
        tol=max(plane_tol_m**2,region.area*1e-10)
        if region.geom_type!="Polygon" or not region.is_valid or abs(sum(x.area for x in pieces)-region.area)>tol:raise ValueError("Invalid planar patch")
        # GEOS CDT retains polygon-boundary vertices. Do not simplify the
        # polygon: a collinear boundary vertex may be a cross-patch junction.
        local=[]
        for tri in constrained_delaunay_triangles(region).geoms:
            v=np.asarray(tri.exterior.coords)[:3]
            if np.linalg.det(v[1:]-v[:1])<0:v=v[::-1]
            try:local.append([index[tuple(x)] for x in v])
            except KeyError:raise ValueError("Unexpected new planar vertex")
        if not local:raise ValueError("Empty patch triangulation")
        new_edges=defaultdict(int)
        for t in local:
            for x,y in zip(t,np.roll(t,-1)):new_edges[tuple(sorted((int(x),int(y))))]+=1
        if {e for e,j in new_edges.items() if j==1}!=boundary or any(j>2 for j in new_edges.values()):
            raise ValueError("Patch changed protected boundary")
        new_region=unary_union([Polygon(xy[t]) for t in local])
        if new_region.symmetric_difference(region).area>tol:raise ValueError("Patch surface coverage changed")
        if len(local)>len(ids):raise ValueError("Patch increased triangle count")
        out.extend(local);out_labels.extend([int(c[ids[0]])]*len(local))
        records.append(dict(source_triangles=len(ids),output_triangles=len(local),boundary_edges=len(boundary),holes=len(region.interiors),label=int(c[ids[0]])))
    ff=np.asarray(out,int);used=np.unique(ff);remap=np.full(len(p),-1,int);remap[used]=np.arange(len(used));ff=remap[ff]
    result=trimesh.Trimesh(vertices=p[used],faces=ff,process=False)
    if not result.is_watertight or not result.is_winding_consistent or result.volume<=0 or not result.nondegenerate_faces().all():raise ValueError("Retopology failed topology check")
    volerr=abs(source.volume-result.volume);areaerr=abs(source.area-result.area)
    if volerr>max(1e-14,source.volume*1e-8) or areaerr>max(1e-12,source.area*1e-8):raise ValueError("Surface/volume gate failed")
    return p[used],ff,np.asarray(out_labels,dtype=c.dtype),dict(source_triangles=len(f),triangles=len(ff),source_vertices=len(p),vertices=len(used),patches=len(groups),
        protected_boundary_edges=len(all_boundaries),volume_error_m3=float(volerr),surface_area_error_m2=float(areaerr),patch_records=records,source_vertex_indices=used.tolist(),
        nonplanar_retopology=False)

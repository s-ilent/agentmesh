"""Recover a convex sharp parent from explicitly selected planar support faces.
Host solver, for rounded/chamfered convex housings only. Not arbitrary unbevel.
"""
import numpy as np
from itertools import combinations
from scipy.spatial import ConvexHull,QhullError
def recover(vertices,faces,support_faces,*,max_expansion_m=.01,tolerance_m=1e-7):
    import trimesh
    p=np.asarray(vertices,float);f=np.asarray(faces);ids=np.asarray(support_faces)
    if p.ndim!=2 or p.shape[1]!=3 or not np.isfinite(p).all() or f.ndim!=2 or f.shape[1]!=3 or f.dtype.kind not in "iu" or len(f)==0 or np.any(f<0) or np.any(f>=len(p)):raise ValueError("Invalid mesh")
    if ids.ndim!=1 or ids.dtype.kind not in "iu" or len(ids)<4 or np.any(ids<0) or np.any(ids>=len(f)) or not np.isfinite(max_expansion_m+tolerance_m) or max_expansion_m<=0 or tolerance_m<=0:raise ValueError("Invalid support selection")
    m=trimesh.Trimesh(vertices=p,faces=f,process=False)
    if not m.is_watertight or not m.is_winding_consistent or not m.is_convex or m.volume<=0:raise ValueError("Expected convex closed outward source")
    origin=p.mean(0);q=p-origin;planes=[]
    for t in q[f[ids]]:
        n=np.cross(t[1]-t[0],t[2]-t[0]);l=np.linalg.norm(n)
        if l<=1e-16:raise ValueError("Degenerate support")
        n/=l;d=float(n@t[0])
        if np.max(q@n-d)>tolerance_m:raise ValueError("Not a supporting plane")
        if not any(np.linalg.norm(n-a)<1e-7 and abs(d-b)<tolerance_m for a,b in planes):planes.append((n,d))
    if not 4<=len(planes)<=32:raise ValueError("Support plane budget")
    a,b=map(np.asarray,zip(*planes))
    # A bounded polytope requires normals to positively span R3.
    try:nh=ConvexHull(a)
    except QhullError as e:raise ValueError("Unbounded support selection") from e
    if np.max(nh.equations[:,3])>=-1e-8:raise ValueError("Unbounded support selection")
    vertices=[]
    for i in combinations(range(len(a)),3):
        aa=a[list(i)]
        if abs(np.linalg.det(aa))<1e-9:continue
        x=np.linalg.solve(aa,b[list(i)])
        if np.max(a@x-b)<=tolerance_m and not any(np.linalg.norm(x-y)<=tolerance_m for y in vertices):vertices.append(x)
    if len(vertices)<4:raise ValueError("No bounded parent")
    v=np.asarray(vertices);h=ConvexHull(v);t=h.simplices.copy()
    for i,row in enumerate(t):
        x,y,z=v[row]
        if np.cross(y-x,z-x)@h.equations[i,:3]<0:t[i]=row[::-1]
    if np.max(q@h.equations[:,:3].T+h.equations[:,3])>tolerance_m:raise ValueError("Parent does not enclose source")
    if not all(np.any(abs(v@n-d)<=tolerance_m) for n,d in planes):raise ValueError("Unused support plane")
    # For convex source, distance to source is convex; maximum over parent
    # is attained at a vertex. Trimesh naive query avoids optional rtree.
    closest,dist,_=trimesh.proximity.closest_point_naive(m,v+origin)
    if dist.max()>max_expansion_m:raise ValueError("Parent expansion exceeds budget")
    result=trimesh.Trimesh(vertices=v+origin,faces=t,process=False)
    if not result.is_watertight or not result.is_convex or not result.is_winding_consistent or result.volume<m.volume-tolerance_m**3:raise ValueError("Invalid recovered parent")
    return dict(schema=1,units="m",vertices=(v+origin).tolist(),faces=t.tolist()),dict(support_planes=len(planes),source_triangles=len(f),parent_triangles=len(t),max_expansion_m=float(dist.max()),source_volume_m3=float(m.volume),parent_volume_m3=float(result.volume))

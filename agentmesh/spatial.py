"""Host placement, socket transforms and collision proxies (metres)."""
import math
import numpy as np
from shapely.geometry import Polygon,MultiPoint
from shapely.affinity import rotate,translate

def rigid(matrix):
    m=np.asarray(matrix,float)
    if m.shape!=(4,4) or not np.isfinite(m).all() or not np.allclose(m[3],[0,0,0,1],atol=1e-10,rtol=0):
        raise ValueError("Expected homogeneous transform")
    r=m[:3,:3]
    if not np.allclose(r.T@r,np.eye(3),atol=1e-8,rtol=0) or abs(np.linalg.det(r)-1)>1e-8:
        raise ValueError("Expected rigid rotation, not scale or reflection")
    return m

def snap(source_socket_local,target_socket_world,*,mate=None):
    """Compute object's world transform. Both socket frames are explicit;
    optional mate is a target-local rigid transform (e.g. face-to-face flip)."""
    s=rigid(source_socket_local);t=rigid(target_socket_world)
    return rigid(t@(np.eye(4) if mate is None else rigid(mate))@np.linalg.inv(s))

def footprint(points):
    p=np.asarray(points,float)
    if p.ndim!=2 or p.shape[1] not in (2,3) or not np.isfinite(p).all() or len(p)<3:raise ValueError("Invalid points")
    q=MultiPoint(p[:,:2]).convex_hull
    if q.geom_type!="Polygon" or q.area<=0:raise ValueError("Degenerate footprint")
    return q

def placed(region,xy,angle_deg=0.):
    if len(xy)!=2 or not np.isfinite([*xy,angle_deg]).all():raise ValueError("Invalid pose")
    return translate(rotate(region,angle_deg,origin=(0,0)),*xy)

def clearance(a,az,b,bz,*,margin=0.):
    """Exact separation for closed vertical prisms; footprint overlap plus
    vertical overlap means an intersection. Boundary contact allowed at margin 0.
    The Euclidean separation of disjoint closed prisms is sqrt(dx²+dz²)."""
    az,bz=np.asarray(az,float),np.asarray(bz,float)
    if az.shape!=(2,) or bz.shape!=(2,) or not np.isfinite(np.r_[az,bz,margin]).all() or az[1]<=az[0] or bz[1]<=bz[0] or margin<0:raise ValueError("Invalid height interval")
    dx=float(a.distance(b));dz=max(0.,float(max(az[0],bz[0])-min(az[1],bz[1])))
    inter=float(a.intersection(b).area)
    height=max(0.,float(min(az[1],bz[1])-max(az[0],bz[0])))
    collision=inter>1e-14 and height>1e-9
    dist=math.hypot(dx,dz)
    return dict(collision=collision,distance_m=dist,overlap_volume_m3=inter*height,passes=not collision and dist+1e-10>=margin)

def choose_pose(region,z_interval,room,obstacles,candidates,*,margin=0.):
    """First feasible caller-ranked pose; no hidden random placement or global
    optimizer. Room boundary clearance is horizontal. Obstacles are prisms."""
    if not room.is_valid or room.is_empty or margin<0 or not np.isfinite(margin):raise ValueError("Invalid room")
    results=[]
    for pose in candidates:
        q=placed(region,pose["xy"],pose.get("angle_deg",0.))
        inside=room.covers(q) and room.boundary.distance(q)+1e-10>=margin
        checks=[clearance(q,z_interval,o["footprint"],o["z_interval"],margin=margin) for o in obstacles]
        ok=bool(inside and all(c["passes"] for c in checks))
        results.append(dict(pose=pose,inside_room=bool(inside),obstacles=checks,accepted=ok))
        if ok:return dict(selected=pose,attempts=results)
    return dict(selected=None,attempts=results)

def convex_proxy(vertices,faces=None):
    """Convex hull and oriented bounding box; no convex decomposition claim."""
    import trimesh
    v=np.asarray(vertices,float)
    if v.ndim!=2 or v.shape[1]!=3 or not np.isfinite(v).all() or len(v)<4:raise ValueError("Invalid point cloud")
    if np.linalg.matrix_rank(v-v.mean(0))!=3:raise ValueError("Expected noncoplanar vertices")
    hull=trimesh.convex.convex_hull(v)
    transform,extents=trimesh.bounds.oriented_bounds(hull)
    local=trimesh.transform_points(v,transform)
    excess=float(np.max(abs(local)-extents/2))
    if excess>1e-8 or not hull.is_watertight or hull.volume<=0:raise ValueError("Invalid collision proxy")
    return dict(hull_vertices=hull.vertices.tolist(),hull_faces=hull.faces.tolist(),hull_volume_m3=float(hull.volume),
                obb_world_to_local=transform.tolist(),obb_extents_m=extents.tolist(),
                obb_max_containment_error_m=max(0.,excess))

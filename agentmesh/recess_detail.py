"""Local blind recesses on an explicit convex planar construction face.

Native Blender constrained triangulation, nested metric offset rings,
actual cavity walls and floor. No boolean cutters or whole-part remesh.
The selected face alone is replaced; unrelated vertices/faces survive.
All dimensions in metres; author the mouth in the returned local frame.
"""
import math
import numpy as np
import bpy
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt
from .refine import _static
from .mesh_edit import _copy,_discard
from .mesh_inspect import bvh,overlaps
from .core import diagnostics

def _cross(a,b):return a[...,0]*b[...,1]-a[...,1]*b[...,0]

def _area(p):return float(_cross(p,np.roll(p,-1,axis=0)).sum()/2)

def _polygon(points):
    p=np.asarray(points,float)
    if p.ndim!=2 or p.shape[1]!=2 or not 3<=len(p)<=256 or not np.isfinite(p).all():raise ValueError("Invalid convex polygon")
    e=np.roll(p,-1,axis=0)-p;length=np.linalg.norm(e,axis=1)
    if np.any(length<1e-8) or _area(p)<=1e-14:raise ValueError("Expected CCW nondegenerate polygon")
    # Every vertex must be on the interior side of each edge. Reject
    # concavity, self-intersections and collinear intermediate vertices.
    dist=_cross(e[:,None,:],p[None,:,:]-p[:,None,:])/length[:,None]
    for i in range(len(p)):
        ids=[j for j in range(len(p)) if j not in (i,(i+1)%len(p))]
        if min(dist[i,ids])<=1e-10:raise ValueError("Expected strictly convex CCW outline")
    return p

def circle(radius_m,*,center=(0,0),segments=32):
    if type(segments) is not int or not 8<=segments<=256 or not np.isfinite(radius_m) or radius_m<=0:raise ValueError("Invalid circle")
    t=np.arange(segments)*2*np.pi/segments
    return _polygon(np.array(center)+radius_m*np.column_stack([np.cos(t),np.sin(t)])).tolist()

def rounded_rectangle(width_m,height_m,radius_m=0.,*,center=(0,0),quarter_segments=8):
    if not np.isfinite([width_m,height_m,radius_m]).all() or min(width_m,height_m)<=0 or not 0<=radius_m<min(width_m,height_m)/2 or type(quarter_segments) is not int or not 1<=quarter_segments<=63:raise ValueError("Invalid rounded rectangle")
    a,b=width_m/2,height_m/2;r=radius_m
    if r==0:p=np.array([[-a,-b],[a,-b],[a,b],[-a,b]])
    else:
        p=[]
        for c,angle in [((a-r,b-r),0),((-a+r,b-r),90),((-a+r,-b+r),180),((a-r,-b+r),270)]:
            t=np.deg2rad(np.linspace(angle,angle+90,quarter_segments+1))
            p.extend(np.array(c)+r*np.column_stack([np.cos(t),np.sin(t)]))
        p=np.asarray(p)
    return _polygon(p+np.asarray(center)).tolist()

def rounded_lip(radius_m,*,segments=8,material_index=None):
    """Sample a quarter-circle mouth transition in offset/depth space.

    Starts tangent to the face plane, ends tangent to the cavity wall.
    The last offset and depth both equal the requested radius. For
    polygonal mouths the radius is measured in the normal section of
    each straight edge; corner junctions are mitered, not toroidal.
    """
    if not np.isfinite(radius_m) or radius_m<=0 or type(segments) is not int or not 2<=segments<=32:raise ValueError("Invalid lip radius or segments")
    rows=[]
    for i in range(1,segments+1):
        a=math.pi*i/(2*segments)
        row=dict(offset_m=radius_m*math.sin(a),depth_m=radius_m*(1-math.cos(a)),smooth=True)
        if i==segments:row.update(offset_m=radius_m,depth_m=radius_m)
        if material_index is not None:row["material_index"]=material_index
        rows.append(row)
    return rows

def face_frame(obj,face_index,*,tangent=(1,0,0),planarity_m=1e-6):
    """Return a right-handed face-local metre frame; tangent is object-local."""
    _static(obj)
    if type(face_index) is not int or not 0<=face_index<len(obj.data.polygons) or not np.isfinite(planarity_m) or planarity_m<=0:raise ValueError("Invalid face or tolerance")
    M=np.asarray(obj.matrix_world,float)
    if not np.allclose(M[:3,:3].T@M[:3,:3],np.eye(3),atol=1e-6,rtol=0):raise ValueError("Apply object scale first")
    obj.data.update();f=obj.data.polygons[face_index];p=np.array([tuple(obj.data.vertices[i].co) for i in f.vertices])
    o=p.mean(0);n=np.array(f.normal);n/=np.linalg.norm(n)
    u=np.asarray(tangent,float)
    if u.shape!=(3,) or not np.isfinite(u).all():raise ValueError("Invalid tangent")
    u=u-n*(u@n)
    if np.linalg.norm(u)<1e-9:raise ValueError("Tangent is parallel to face normal")
    u/=np.linalg.norm(u);v=np.cross(n,u)
    if np.max(abs((p-o)@n))>planarity_m:raise ValueError("Selected face is not planar")
    xy=_polygon(np.column_stack([(p-o)@u,(p-o)@v]))
    return dict(origin=o.tolist(),u=u.tolist(),v=v.tolist(),normal=n.tolist(),outline=xy.tolist(),vertex_indices=list(f.vertices))

def _distance_to_edges(poly,points):
    e=np.roll(poly,-1,axis=0)-poly
    return _cross(e[:,None,:],points[None,:,:]-poly[:,None,:])/np.linalg.norm(e,axis=1)[:,None]

def _offset(p,d):
    e=np.roll(p,-1,axis=0)-p
    n=np.column_stack([-e[:,1],e[:,0]])/np.linalg.norm(e,axis=1)[:,None]
    b=np.einsum("ij,ij->i",n,p)+d
    q=np.array([np.linalg.solve(n[[i-1,i]],b[[i-1,i]]) for i in range(len(p))])
    q=_polygon(q)
    if _distance_to_edges(p,q).min()<d-1e-8:raise ValueError("Inward offset collapses polygon")
    # Reject offsets that crossed the collapse point and re-expanded.
    if _area(q)>_area(p)+1e-12:raise ValueError("Offset area increased")
    return q

def _separation(a,b):
    # Positive separating projection gap is a conservative Euclidean
    # clearance lower bound for two convex polygons.
    gaps=[]
    for p in (a,b):
        e=np.roll(p,-1,axis=0)-p
        n=np.column_stack([-e[:,1],e[:,0]])/np.linalg.norm(e,axis=1)[:,None]
        aa=a@n.T;bb=b@n.T
        gaps.extend(np.maximum(bb.min(0)-aa.max(0),aa.min(0)-bb.max(0)))
    return float(max(gaps))

def _triangulate(outer,holes):
    loops=[outer,*holes];q=np.concatenate(loops);edges=[];start=0
    for loop in loops:
        edges.extend((start+i,start+(i+1)%len(loop)) for i in range(len(loop)));start+=len(loop)
    scale=float(np.ptp(outer,axis=0).max())
    vv,ee,ff,ids,_,_=delaunay_2d_cdt([Vector(x/scale) for x in q],edges,[],0,1e-8,True)
    if len(vv)!=len(q) or any(len(i)!=1 for i in ids):raise ValueError("CDT inserted or merged vertices")
    mapping=[i[0] for i in ids]
    if sorted(mapping)!=list(range(len(q))):raise ValueError("CDT changed vertex identities")
    result=[]
    for f in ff:
        if len(f)!=3:raise ValueError("Expected triangles")
        t=[mapping[i] for i in f];p=q[t]
        if _area(p)<0:t=t[::-1];p=q[t]
        c=p.mean(0)[None,:]
        if _distance_to_edges(outer,c).min()<-1e-9 or any(_distance_to_edges(h,c).min()>-1e-10 for h in holes):continue
        result.append(t)
    expected=_area(outer)-sum(_area(h) for h in holes)
    area=sum(_area(q[t]) for t in result)
    if abs(area-expected)>max(1e-12,expected*1e-7):raise ValueError("Face triangulation area mismatch")
    from collections import Counter
    counts=Counter(tuple(sorted((a,b))) for t in result for a,b in zip(t,np.roll(t,-1)))
    boundary={tuple(sorted(x)) for x in edges}
    if any(counts.get(x)!=1 for x in boundary) or any(n!=(1 if e in boundary else 2) for e,n in counts.items()):raise ValueError("Face triangulation incidence mismatch")
    return result

def _pre_uv(obj):
    _static(obj)
    mesh=obj.data
    if mesh.uv_layers or obj.vertex_groups or mesh.color_attributes or mesh.has_custom_normals:
        raise ValueError("Recess refinement requires explicit pre-UV construction mesh")
    allowed={"position",".edge_verts",".corner_vert",".corner_edge","material_index","sharp_face","sharp_edge"}
    if any(a.name not in allowed and not a.name.startswith((".select_",".hide_")) for a in mesh.attributes):raise ValueError("Unsupported mesh attributes")
    if any(s.link!="DATA" or s.material is None for s in obj.material_slots):raise ValueError("Expected mesh-linked nonempty material slots")

def recess_face(obj,face_index,pockets,*,tangent=(1,0,0),min_ligament_m=.001,min_floor_m=.001,planarity_m=1e-6):
    """Replace one convex planar face with one or more disjoint blind cavities.

    Pocket: outline (CCW, face-local), stages [{offset_m, depth_m,
    material_index?, smooth?}, ...], optional floor_material_index.
    The implicit mouth is (offset=0, depth=0). Offsets and depths are
    nondecreasing; every stage must advance at least one. Offset is
    perpendicular to the original polygon edges, not radial scaling.
    Thickness is a sampled inward-ray gate; not a global wall guarantee.
    """
    _pre_uv(obj);frame=face_frame(obj,face_index,tangent=tangent,planarity_m=planarity_m)
    if not np.isfinite([min_ligament_m,min_floor_m]).all() or min(min_ligament_m,min_floor_m)<=0:raise ValueError("Invalid clearance gates")
    pockets=list(pockets)
    if not 1<=len(pockets)<=32:raise ValueError("Expected 1..32 pockets")
    mesh=obj.data;before=diagnostics(obj)
    if before["nonmanifold_edges"] or before["degenerate_faces"] or before["volume_m3"]<=0:raise ValueError("Expected closed outward source solid")
    old_p=np.array([tuple(v.co) for v in mesh.vertices],float)
    mesh.calc_loop_triangles();old_t=np.array([tuple(t.vertices) for t in mesh.loop_triangles],int)
    if overlaps(old_p,old_t)["pair_count"]:raise ValueError("Source has detected nonadjacent intersections")
    tree=bvh(old_p,old_t)
    o,u,v,n,outer=map(np.asarray,(frame["origin"],frame["u"],frame["v"],frame["normal"],frame["outline"]))
    face=mesh.polygons[face_index];default_mat=face.material_index
    def matid(value):
        if type(value) is not int or not 0<=value<max(1,len(mesh.materials)):raise ValueError("Invalid material index")
        return value
    def xyz(p,d):return o+p[:,0,None]*u+p[:,1,None]*v-d*n
    data=[];holes=[];clearances=[];volume=0.;floor_samples=[]
    for pocket in pockets:
        mouth=_polygon(pocket["outline"])
        wall=float(_distance_to_edges(outer,mouth).min())
        if wall<min_ligament_m:raise ValueError("Pocket violates outer face ligament")
        gaps=[_separation(mouth,h) for h in holes]
        if gaps and min(gaps)<min_ligament_m:raise ValueError("Pockets overlap or violate inter-pocket ligament")
        clearances.append(min([wall,*gaps]));holes.append(mouth)
        prev=mouth;off=depth=0.;stages=[];removed=0.
        for row in pocket["stages"]:
            a=float(row["offset_m"]);d=float(row["depth_m"])
            if not np.isfinite([a,d]).all() or a<off or d<depth or (a==off and d==depth):raise ValueError("Stages must advance inward or deeper")
            ring=_offset(mouth,a) if a>0 else mouth.copy()
            if d>depth:removed+=(d-depth)*(_area(prev)+4*_area((prev+ring)/2)+_area(ring))/6
            stages.append((ring,d,matid(row.get("material_index",default_mat)),bool(row.get("smooth",False))))
            prev,off,depth=ring,a,d
        if not stages or depth<=0 or len(stages)>64:raise ValueError("Expected bounded positive-depth stages")
        # Probe every ring vertex, edge midpoint, and center, using the
        # maximum requested depth conservatively for the whole mouth.
        for ring in [mouth,*[r[0] for r in stages]]:
            floor_samples.extend((p,depth) for p in np.concatenate([ring,(ring+np.roll(ring,-1,axis=0))/2,ring.mean(0)[None,:]]))
        volume+=removed;data.append((mouth,stages,matid(pocket.get("floor_material_index",default_mat)),removed))
    if len(floor_samples)>100000:raise ValueError("Thickness probe budget exceeded")
    minimum=np.inf;eps=max(1e-7,planarity_m*2)
    for xy,depth in floor_samples:
        p=xyz(xy[None,:],0)[0]
        loc,nn,idx,dist=tree.ray_cast(Vector(p-eps*n),Vector(-n))
        if idx is None:raise ValueError("No backing surface at cavity probe")
        remaining=float(dist+eps-depth);minimum=min(minimum,remaining)
        if remaining<min_floor_m:raise ValueError("Pocket violates sampled floor thickness")
    verts=old_p.tolist();faces=[];mats=[];smooth=[]
    for f in mesh.polygons:
        if f.index!=face_index:faces.append(list(f.vertices));mats.append(f.material_index);smooth.append(f.use_smooth)
    untouched=len(faces)
    def addface(f,m,s=False):faces.append(list(f));mats.append(m);smooth.append(s)
    mouth_ids=[]
    for h in holes:
        ids=list(range(len(verts),len(verts)+len(h)));verts.extend(xyz(h,0).tolist());mouth_ids.append(ids)
    flat_ids=frame["vertex_indices"]+[i for loop in mouth_ids for i in loop]
    for t in _triangulate(outer,holes):addface([flat_ids[i] for i in t],default_mat,face.use_smooth)
    for (mouth,stages,floor_mat,removed),last in zip(data,mouth_ids):
        for ring,depth,m,s in stages:
            ids=list(range(len(verts),len(verts)+len(ring)));verts.extend(xyz(ring,depth).tolist())
            for i in range(len(ring)):
                j=(i+1)%len(ring);addface([last[i],last[j],ids[j],ids[i]],m,s)
            last=ids
        addface(last,floor_mat)
    cp=_copy(obj,obj.name+".recess-detail");copied=cp.data
    new=bpy.data.meshes.new(mesh.name+".recess-detail")
    try:
        new.from_pydata(verts,[],faces);new.update()
        if new.validate(verbose=False):raise ValueError("Generated mesh required repair")
        for m in mesh.materials:new.materials.append(m)
        for f,m,s in zip(new.polygons,mats,smooth):f.material_index=m;f.use_smooth=s
        sharp={tuple(sorted(e.vertices)) for e in mesh.edges if e.use_edge_sharp}
        for e in new.edges:
            if tuple(sorted(e.vertices)) in sharp:e.use_edge_sharp=True
        cp.data=new
        if copied.users==0:bpy.data.meshes.remove(copied)
        bpy.context.view_layer.update();after=diagnostics(cp)
        p=np.array([tuple(v.co) for v in new.vertices]);new.calc_loop_triangles();f=np.array([tuple(t.vertices) for t in new.loop_triangles],int)
        if after["nonmanifold_edges"] or after["degenerate_faces"] or after["volume_m3"]<=0 or overlaps(p,f)["pair_count"]:raise ValueError("Cavity creates invalid solid or detected nonadjacent intersection")
        if not np.array_equal(old_p,p[:len(old_p)]) or [list(x.vertices) for x in new.polygons[:untouched]]!=faces[:untouched]:raise ValueError("Untouched construction changed")
        actual=before["volume_m3"]-after["volume_m3"]
        if abs(actual-volume)>max(1e-11,volume*1e-4,before["volume_m3"]*2e-7):raise ValueError("Removed volume mismatch")
        return cp,dict(pockets=len(pockets),preserved_vertices=len(old_p),preserved_faces=untouched,source_unchanged=True,
            min_ligament_lower_bound_m=min(clearances),min_sampled_floor_m=float(minimum),floor_probe_count=len(floor_samples),
            removed_volume_m3=actual,expected_removed_volume_m3=volume,before=before,after=after,
            detected_nonadjacent_intersections=0,global_thickness_certified=False,frame=frame)
    except Exception:
        assigned=cp.data==new
        _discard(cp)
        if not assigned and new.users==0:bpy.data.meshes.remove(new)
        raise

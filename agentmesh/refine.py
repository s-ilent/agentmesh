"""Local hard-surface refinement of an existing authored part.

Explicit face and edge selection, never global automatic smoothing.
Normals/plane corrections retain topology and mesh attributes; edge
bevels deliberately operate on pre-UV construction geometry.
"""
import bpy,bmesh,numpy as np
from mathutils import Vector
from .normal_audit import audit
from .mesh_edit import _copy,_discard,_check,sampled_distance
from .mesh_inspect import evaluated,bvh,overlaps
from .core import diagnostics,select

def _static(o):
    if o.type!="MESH" or o.mode!="OBJECT" or o.modifiers or o.data.shape_keys or o.constraints or o.animation_data:
        raise ValueError("Expected static explicit mesh without shape keys/modifiers/animation")
    mat=np.asarray(o.matrix_world,float)
    if not np.isfinite(mat).all() or np.linalg.det(mat[:3,:3])<=1e-12:raise ValueError("Expected positive nonsingular transform")
    return mat

def _ids(o,ids):
    ids=list(ids)
    if not ids or any(type(i) is not int or not 0<=i<len(o.data.polygons) for i in ids) or len(set(ids))!=len(ids):raise ValueError("Invalid face selection")
    return ids

def _corner_normals(o):
    o.data.update()
    return np.array([tuple(n.vector) for n in o.data.corner_normals],float)

def _angles(a,b):
    if not len(a):return np.zeros(1)
    a=a/np.linalg.norm(a,axis=1)[:,None];b=b/np.linalg.norm(b,axis=1)[:,None]
    return np.rad2deg(np.arctan2(np.linalg.norm(np.cross(a,b),axis=1),np.einsum("ij,ij->i",a,b)))

def flatten_normals(obj,face_indices,*,max_angle_deg=.25,planarity_m=1e-6,max_other_change_deg=.15):
    """Correct selected planar corner normals without touching positions.

    Existing unselected split normals are retained within tolerance,
    including previously authored custom normals. Blender may split a
    smoothing fan to represent the requested directions; the actual
    resulting corner normals are checked rather than assuming success.
    A changed tangent frame requires rebaking existing tangent-space maps.
    """
    matrix=_static(obj);ids=_ids(obj,face_indices)
    if not np.isfinite(max_other_change_deg) or not 0<=max_other_change_deg<5:raise ValueError("Invalid normal preservation tolerance")
    before=audit(obj,ids,max_angle_deg=max_angle_deg,planarity_m=planarity_m)
    orig=_corner_normals(obj);desired=orig.copy();chosen=np.zeros(len(orig),bool)
    for i in ids:
        f=obj.data.polygons[i];ii=list(f.loop_indices)
        desired[ii]=tuple(f.normal);chosen[ii]=True
    cp=_copy(obj,obj.name+".planar-normals")
    try:
        cp.data.normals_split_custom_set(desired.tolist())
        cp.data.update();bpy.context.view_layer.update()
        actual=_corner_normals(cp)
        after=audit(cp,ids,max_angle_deg=max_angle_deg,planarity_m=planarity_m)
        inv=np.linalg.inv(matrix[:3,:3])
        other=float(_angles(orig[~chosen]@inv,actual[~chosen]@inv).max())
        if not after["passes"] or other>max_other_change_deg:raise ValueError("Unable to correct selected normals within preservation gates")
        return cp,dict(before=before,after=after,selected_corners=int(chosen.sum()),
            max_unselected_normal_change_deg=other,source_unchanged=True,
            geometry_changed=False,tangent_space_rebake_required=True)
    except Exception:_discard(cp);raise

def align_planes(obj,patches,*,max_move_m,max_edge_strain=.1,pinned_vertices=(),max_plane_error_m=2e-6,min_normal_dot=.5):
    """Fit explicitly selected face patches onto authored world-space planes.

    Each patch has faces, point_m and normal. Shared vertices satisfy
    all incident plane equations simultaneously via minimum-norm
    displacement; incompatible constraints and excessive edits reject.
    Unselected vertices stay fixed. Unselected faces sharing moved
    vertices may change; inspect their resulting geometry. UV and other
    attributes are copied, not reparameterized.
    """
    matrix=_static(obj)
    if obj.data.has_custom_normals:raise ValueError("Clear/re-author custom normals before geometry correction")
    if not np.isfinite([max_move_m,max_edge_strain,max_plane_error_m,min_normal_dot]).all() or max_move_m<=0 or max_edge_strain<0 or max_plane_error_m<=0 or not 0<min_normal_dot<=1:raise ValueError("Invalid plane edit limits")
    local=np.array([tuple(v.co) for v in obj.data.vertices],float)
    world=local@matrix[:3,:3].T+matrix[:3,3]
    pins=set(pinned_vertices)
    if any(type(i) is not int or not 0<=i<len(local) for i in pins):raise ValueError("Invalid pin")
    equations={};faces=set();specs=[]
    for patch in patches:
        ids=_ids(obj,patch["faces"]);point=np.asarray(patch["point_m"],float);n=np.asarray(patch["normal"],float)
        if point.shape!=(3,) or n.shape!=(3,) or not np.isfinite(point).all() or not np.isfinite(n).all() or np.linalg.norm(n)<1e-12 or faces.intersection(ids):raise ValueError("Invalid or duplicate plane patch")
        n=n/np.linalg.norm(n);d=float(n@point);faces.update(ids)
        vertices=sorted({i for j in ids for i in obj.data.polygons[j].vertices})
        for i in vertices:equations.setdefault(i,[]).append((n,d))
        specs.append((ids,vertices,n,d))
    if not equations:raise ValueError("No plane patches")
    edited=world.copy()
    for i,eq in equations.items():
        A=np.array([n for n,d in eq]);b=np.array([d for n,d in eq])-A@world[i]
        dx=np.zeros(3) if i in pins else np.linalg.lstsq(A,b,rcond=1e-10)[0]
        if np.max(abs(A@dx-b))>max_plane_error_m*.5:raise ValueError("Incompatible plane or pinned constraint")
        edited[i]+=dx
    movement=np.linalg.norm(edited-world,axis=1)
    if movement.max()>max_move_m:raise ValueError("Plane edit exceeds movement budget")
    edges=np.array([tuple(e.vertices) for e in obj.data.edges],int)
    l0=np.linalg.norm(world[edges[:,1]]-world[edges[:,0]],axis=1)
    l1=np.linalg.norm(edited[edges[:,1]]-edited[edges[:,0]],axis=1)
    if np.any(l0<=1e-12) or np.any(l1<=1e-12):raise ValueError("Degenerate edge")
    strain=float(np.max(abs(l1/l0-1)))
    if strain>max_edge_strain:raise ValueError("Plane edit exceeds edge strain budget")
    obj.data.calc_loop_triangles();tri=np.array([tuple(t.vertices) for t in obj.data.loop_triangles],int)
    def normals(p):
        q=p[tri];n=np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0]);a=np.linalg.norm(n,axis=1)
        if np.any(a<=1e-14):raise ValueError("Degenerate triangle")
        return n/a[:,None]
    ndot=float(np.min(np.einsum("ij,ij->i",normals(world),normals(edited))))
    if ndot<min_normal_dot:raise ValueError("Plane edit folds or excessively rotates a face")
    if overlaps(world,tri)["pair_count"]:raise ValueError("Source already has detected nonadjacent intersections")
    cp=_copy(obj,obj.name+".aligned-planes")
    try:
        target=(edited-matrix[:3,3])@np.linalg.inv(matrix[:3,:3]).T
        for i in equations:
            if i not in pins:cp.data.vertices[i].co=target[i]
        cp.data.update();bpy.context.view_layer.update()
        actual,ff=evaluated(cp)
        if not np.array_equal(tri,ff):
            # N-gon triangulation may change when corrected; check actual
            # resulting evaluated topology and reject changed triangulation.
            raise ValueError("Triangulation changed; use an explicit triangulated source")
        if overlaps(actual,ff)["pair_count"]:raise ValueError("Plane edit creates nonadjacent intersections")
        maxerr=max(float(abs(actual[v]@n-d).max()) for _,v,n,d in specs)
        if maxerr>max_plane_error_m:raise ValueError("Actual plane correction exceeds tolerance")
        unselected=sorted(set(range(len(world)))-set(equations))
        fixed=sorted(set(unselected)|pins)
        fixed_error=float(np.max(np.linalg.norm(actual[fixed]-world[fixed],axis=1))) if fixed else 0.
        if fixed_error>1e-7:raise ValueError("Unselected/pinned vertex moved")
        return cp,dict(patches=len(specs),selected_faces=len(faces),moved_vertices=int(np.sum(movement>1e-9)),
            max_move_m=float(movement.max()),max_edge_strain=strain,min_triangle_normal_dot=ndot,
            max_plane_error_m=maxerr,max_fixed_vertex_error_m=fixed_error,
            detected_nonadjacent_intersections=0,source_unchanged=True,uv_reparameterized=False,rebake_required=True)
    except Exception:_discard(cp);raise

def bevel_widths(obj,edge_widths,*,segments=4,profile=.5,max_error_m=None,protected_vertices=(),protected_tolerance_m=1e-6):
    """One native weighted bevel with individual authored edge offsets.

    Static pre-UV source. Use the maximum requested width as modifier
    width and normalized per-edge weights. Interacting corners can change
    the actual bevel shape; widths are modifier inputs, not certified CAD
    fillet radii. No automatic bevel clamping.
    """
    _check(obj);_static(obj)
    if type(segments) is not int or not 1<=segments<=32 or not np.isfinite(profile) or not 0<profile<1 or not np.isfinite(protected_tolerance_m) or protected_tolerance_m<=0:raise ValueError("Invalid bevel settings")
    if max_error_m is not None and (not np.isfinite(max_error_m) or max_error_m<0):raise ValueError("Invalid surface budget")
    rows={}
    for row in edge_widths:
        e=tuple(sorted(row["vertices"]));w=float(row["width_m"])
        if len(e)!=2 or e[0]==e[1] or any(type(i) is not int for i in e) or e in rows or not np.isfinite(w) or w<=0:raise ValueError("Invalid bevel edge width")
        rows[e]=w
    if not rows:raise ValueError("No bevel widths")
    source=diagnostics(obj)
    if source["nonmanifold_edges"] or source["degenerate_faces"] or source["volume_m3"]<=0:raise ValueError("Expected closed source solid")
    bm=bmesh.new()
    try:
        bm.from_mesh(obj.data);bm.verts.index_update();bm.normal_update()
        lookup={tuple(sorted(v.index for v in e.verts)):e for e in bm.edges}
        if not set(rows)<=set(lookup) or any(not lookup[e].is_manifold or abs(lookup[e].calc_face_angle_signed())<1e-5 for e in rows):raise ValueError("Expected explicit nonplanar edges")
    finally:bm.free()
    ids=list(protected_vertices)
    if any(type(i) is not int or not 0<=i<len(obj.data.vertices) for i in ids):raise ValueError("Invalid protected vertex")
    cp=_copy(obj,obj.name+".local-bevel")
    try:
        width=max(rows.values());attr=cp.data.attributes.new("bevel_weight_edge","FLOAT","EDGE")
        for e in cp.data.edges:attr.data[e.index].value=rows.get(tuple(sorted(e.vertices)),0.)/width
        mod=cp.modifiers.new("Authored local bevel widths","BEVEL")
        mod.limit_method="WEIGHT";mod.width=width;mod.offset_type="OFFSET";mod.segments=segments;mod.profile=profile;mod.use_clamp_overlap=False
        select(cp);bpy.ops.object.modifier_apply(modifier=mod.name)
        # Remove internal temporary weight attributes from frozen result.
        if cp.data.attributes.get("bevel_weight_edge"):cp.data.attributes.remove(cp.data.attributes["bevel_weight_edge"])
        cp.data.update();bpy.context.view_layer.update()
        after=diagnostics(cp);p,f=evaluated(cp)
        if after["nonmanifold_edges"] or after["degenerate_faces"] or after["volume_m3"]<=0 or after["faces"]<=source["faces"] or overlaps(p,f)["pair_count"]:raise ValueError("Invalid weighted bevel geometry")
        err=sampled_distance(obj,cp);maxerr=max(x["max_m"] for x in err.values())
        if max_error_m is not None and maxerr>max_error_m:raise ValueError("Weighted bevel exceeds sampled surface budget")
        original,_=evaluated(obj)
        protected=max((float(np.min(np.linalg.norm(p-original[i],axis=1))) for i in ids),default=0.)
        if protected>protected_tolerance_m:raise ValueError("Protected vertex position not retained")
        return cp,dict(selected_edges=len(rows),widths_m=sorted(rows.values()),segments=segments,
            before=source,after=after,max_sampled_distance_m=maxerr,max_protected_vertex_error_m=protected,
            source_unchanged=True,actual_fillet_radius_certified=False)
    except Exception:_discard(cp);raise

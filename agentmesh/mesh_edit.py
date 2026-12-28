"""Non-destructive Blender pre-UV mesh repair and retopology candidates.

Operates on one explicit static part at a time. Source is never changed.
No silent destruction of UVs, vertex groups, shape keys, or material assignments.
Remesh output is a candidate, not accepted production geometry.
"""
import bpy,bmesh,numpy as np
from mathutils import Vector
from .core import select,diagnostics
from .mesh_inspect import evaluated,bvh

def _check(o):
    if o.type!="MESH" or o.mode!="OBJECT" or o.modifiers or o.data.shape_keys or o.data.uv_layers or o.vertex_groups or o.data.color_attributes or o.data.has_custom_normals or len(o.data.materials)>1:
        raise ValueError("Expected plain static pre-UV mesh with at most one material; "
                         "inspect object type/mode, modifiers, shape keys, UVs, groups, color attributes, "
                         "custom normals and material slots. Use the editable construction part, "
                         "not the accepted baked receiver (see AGENT_QUICKSTART.md).")
    if len(o.data.materials)==1 and o.data.materials[0] is None:raise ValueError("Empty material slot")
    allowed={"position",".edge_verts",".corner_vert",".corner_edge","material_index","sharp_face","sharp_edge"}
    if any(a.name not in allowed and not a.name.startswith((".select_",".hide_")) for a in o.data.attributes):
        raise ValueError("Unsupported source mesh attributes")
    if not np.allclose(o.matrix_world.to_3x3().transposed()@o.matrix_world.to_3x3(),np.eye(3),atol=1e-6,rtol=0) or o.matrix_world.to_3x3().determinant()<=0:
        raise ValueError("Apply scale and mirroring before mesh edit")

def _copy(o,name):
    q=o.copy();q.data=o.data.copy();bpy.context.collection.objects.link(q);q.name=name
    q.parent=None;q.matrix_world=o.matrix_world.copy()
    return q

def _discard(q):
    me=q.data;bpy.data.objects.remove(q,do_unlink=True)
    if me.users==0:bpy.data.meshes.remove(me)

def repair(o,*,weld_m=1e-6,fill_holes_max_edges=0):
    """Merge nearby vertices, dissolve degenerate edges, remove isolated
    vertices, recalculate normals. Optional bounded hole fill (explicit).
    Existing open surfaces are not automatically converted into solids."""
    _check(o)
    if not np.isfinite(weld_m) or weld_m<=0 or type(fill_holes_max_edges) is not int or fill_holes_max_edges<0:
        raise ValueError("Invalid repair parameters")
    q=_copy(o,o.name+".repair")
    bm=bmesh.new()
    try:
        before=diagnostics(q);bm.from_mesh(q.data)
        bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=weld_m)
        bmesh.ops.dissolve_degenerate(bm,edges=list(bm.edges),dist=weld_m)
        loose=[v for v in bm.verts if not v.link_faces]
        if loose:bmesh.ops.delete(bm,geom=loose,context="VERTS")
        added=0
        if fill_holes_max_edges>=3:
            boundary=[e for e in bm.edges if e.is_boundary]
            # holes_fill sides limits the maximum boundary length.
            result=bmesh.ops.holes_fill(bm,edges=boundary,sides=fill_holes_max_edges)
            added=len(result.get("faces",[]))
        bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
        bm.to_mesh(q.data);q.data.update()
        after=diagnostics(q)
        if after["faces"]==0 or after["degenerate_faces"] or (before["nonmanifold_edges"]==0 and after["nonmanifold_edges"]):
            raise ValueError("Repair produced invalid or newly open mesh")
        return q,dict(before=before,after=after,hole_faces_added=added,source_unchanged=True)
    except Exception:_discard(q);raise
    finally:bm.free()

def _surface_samples(p,f):
    # Deterministic vertex, edge midpoint and centroid samples; this is not
    # exact Hausdorff distance or proof of topology equivalence.
    t=p[f]
    return np.concatenate([p,t.mean(1),((t+np.roll(t,1,axis=1))*.5).reshape(-1,3)])

def sampled_distance(a,b):
    pa,fa=evaluated(a);pb,fb=evaluated(b)
    def direction(p,f,q,g):
        tree=bvh(q,g);samples=_surface_samples(p,f)
        d=np.array([tree.find_nearest(Vector(x))[3] for x in samples],float)
        return dict(samples=len(d),max_m=float(d.max()),p95_m=float(np.quantile(d,.95)),rms_m=float(np.sqrt(np.mean(d*d))))
    return dict(source_to_candidate=direction(pa,fa,pb,fb),candidate_to_source=direction(pb,fb,pa,fa))

def remesh(o,*,mode="quad",target_faces=1000,voxel_m=.002,max_error_m=None,seed=0,feature_error_m=None,feature_angle_deg=35.,feature_spacing_m=.001):
    """Native Blender QuadriFlow or voxel remesh with sampled two-way error.
    One part only. Candidate may lose small features; no UV or attribute transfer.
    Set max_error_m for a hard sampled-distance rejection gate."""
    _check(o)
    if mode not in ("quad","voxel"):raise ValueError("Invalid remesh mode")
    if type(target_faces) is not int or target_faces<16 or not np.isfinite(voxel_m) or voxel_m<=0:raise ValueError("Invalid remesh parameters")
    if max_error_m is not None and (not np.isfinite(max_error_m) or max_error_m<0):raise ValueError("Invalid error budget")
    before=diagnostics(o)
    if before["nonmanifold_edges"] or before["degenerate_faces"] or before["volume_m3"]<=0:raise ValueError("Expected closed source solid")
    q=_copy(o,o.name+"."+mode)
    try:
        select(q)
        if mode=="quad":
            result=bpy.ops.object.quadriflow_remesh(use_mesh_symmetry=False,use_preserve_sharp=True,use_preserve_boundary=True,target_faces=target_faces,seed=seed)
        else:
            q.data.remesh_voxel_size=voxel_m
            result=bpy.ops.object.voxel_remesh()
        if "FINISHED" not in result:raise ValueError("Remesh failed")
        # Native remesh discards face assignment; one material is unambiguous.
        if len(o.data.materials)==1:
            q.data.materials.clear()
            q.data.materials.append(o.data.materials[0])
            for face in q.data.polygons:face.material_index=0
        q.data.update();bpy.context.view_layer.update()
        after=diagnostics(q)
        if after["nonmanifold_edges"] or after["degenerate_faces"] or after["volume_m3"]<=0:raise ValueError("Remesh produced invalid solid")
        error=sampled_distance(o,q)
        maximum=max(x["max_m"] for x in error.values())
        if max_error_m is not None and maximum>max_error_m:raise ValueError("Remesh exceeded sampled surface error budget")
        features=None
        if feature_error_m is not None:
            from .feature_guard import sharp_segments,compare
            pa,fa=evaluated(o);pb,fb=evaluated(q)
            features=compare(sharp_segments(pa,fa,angle_deg=feature_angle_deg),
                             sharp_segments(pb,fb,angle_deg=feature_angle_deg),
                             max_error_m=feature_error_m,spacing_m=feature_spacing_m)
        return q,dict(status="candidate",mode=mode,feature_gate=features,before=before,after=after,sampled_distance=error,
            max_sampled_distance_m=maximum,source_unchanged=True,
            exact_hausdorff_certified=False,uv_transfer=False)
    except Exception:_discard(q);raise


def bevel_edges(o, edges, *, width_m, segments=3, profile=.5, max_error_m=None):
    """Round selected explicit vertex-index edges on a fresh pre-UV copy.
    Width is an offset, not a CAD radius; reject overlap/invalid topology.
    Single width per operation. Source indices are not stable after bevel.
    """
    _check(o)
    if not np.isfinite(width_m+profile) or width_m<=0 or not 0<profile<1 or type(segments) is not int or not 1<=segments<=32:
        raise ValueError('Invalid bevel settings')
    if max_error_m is not None and (not np.isfinite(max_error_m) or max_error_m<0):raise ValueError('Invalid bevel error budget')
    keys=[tuple(sorted(x)) for x in edges]
    if not keys or any(len(x)!=2 or x[0]==x[1] or any(type(i) is not int for i in x) for x in keys) or len(set(keys))!=len(keys):raise ValueError('Invalid edge selection')
    before=diagnostics(o)
    if before['nonmanifold_edges'] or before['degenerate_faces'] or before['volume_m3']<=0:raise ValueError('Expected closed source solid')
    q=_copy(o,o.name+'.bevel');bm=bmesh.new()
    try:
        bm.from_mesh(q.data);bm.verts.index_update();bm.normal_update()
        lookup={tuple(sorted(v.index for v in e.verts)):e for e in bm.edges}
        if not set(keys)<=set(lookup):raise ValueError('Unknown source edge: pass current mesh vertex-index pairs (tuple(e.vertices)), not edge IDs')
        selected=[lookup[k] for k in keys]
        if any(not e.is_manifold or abs(e.calc_face_angle_signed())<1e-5 for e in selected):raise ValueError('Expected nonplanar manifold edges')
        result=bmesh.ops.bevel(bm,geom=selected,offset=width_m,offset_type='OFFSET',segments=segments,profile=profile,affect='EDGES',clamp_overlap=False)
        if not result['faces']:raise ValueError('No bevel faces created')
        created=len(result['faces']);bm.normal_update();bm.to_mesh(q.data);q.data.update();bpy.context.view_layer.update()
        after=diagnostics(q)
        if after['nonmanifold_edges'] or after['degenerate_faces'] or after['volume_m3']<=0:raise ValueError('Invalid bevel candidate')
        from .mesh_inspect import overlaps
        p,f=evaluated(q)
        if overlaps(p,f)['pair_count']:raise ValueError('Bevel candidate has nonadjacent triangle intersections')
        error=sampled_distance(o,q);maximum=max(x['max_m'] for x in error.values())
        if max_error_m is not None and maximum>max_error_m:raise ValueError(f'Bevel exceeds sampled surface error budget: {maximum:.6g} m > {max_error_m:.6g} m; inspect selection, width and segments')
        return q,dict(selected_edges=len(keys),bevel_faces=created,width_m=width_m,segments=segments,before=before,after=after,sampled_distance=error,source_unchanged=True)
    except Exception:_discard(q);raise
    finally:bm.free()

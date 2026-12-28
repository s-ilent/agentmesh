"""Pre-UV feature-locked curved simplification using the existing meshoptimizer backend."""
import numpy as np
from collections import defaultdict
from .native import simplify_arrays
from .blender_native import _topology,_distance
from .mesh_edit import _check
from .mesh_inspect import evaluated,overlaps
from .core import diagnostics

def simplify(obj,*,ratio=.5,max_error_m=.001,max_sampled_distance_m=.001,
             feature_angle_deg=35.,protected_edges=(),face_labels=None,max_volume_error=.03):
    import bpy
    _check(obj)
    if not np.isfinite([ratio,max_error_m,max_sampled_distance_m,feature_angle_deg,max_volume_error]).all() or not 0<ratio<=1 or min(max_error_m,max_sampled_distance_m,max_volume_error)<0 or not 0<feature_angle_deg<180:
        raise ValueError("Invalid simplification settings")
    before=diagnostics(obj)
    if before["nonmanifold_edges"] or before["degenerate_faces"] or before["volume_m3"]<=0:raise ValueError("Expected closed source")
    p,f=evaluated(obj)
    labels=np.zeros(len(f),int) if face_labels is None else np.asarray(face_labels)
    if labels.shape!=(len(f),) or labels.dtype.kind not in "iu":raise ValueError("Expected per-triangle integer labels")
    tri=p[f];cross=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]);length=np.linalg.norm(cross,axis=1)
    if np.any(length<=1e-16):raise ValueError("Degenerate source")
    normals=cross/length[:,None];vn=np.zeros_like(p)
    for i in range(3):np.add.at(vn,f[:,i],cross)
    norm=np.linalg.norm(vn,axis=1)
    if np.any(norm<=1e-16):raise ValueError("Unused or invalid vertex")
    vn/=norm[:,None]
    edges=defaultdict(list)
    for i,t in enumerate(f):
        for a,b in zip(t,np.roll(t,-1)):edges[tuple(sorted((int(a),int(b))))].append(i)
    if any(len(v)!=2 for v in edges.values()):raise ValueError("Nonmanifold source")
    locked=set()
    for e in protected_edges:
        if len(e)!=2 or any(not isinstance(k,(int,np.integer)) for k in e):raise ValueError("Invalid protected edge")
        locked.add(tuple(sorted(map(int,e))))
    if not locked<=set(edges):raise ValueError("Unknown protected edge")
    sharp={tuple(sorted(map(int,e.vertices))) for e in obj.data.edges if e.use_edge_sharp}
    for e,(a,b) in edges.items():
        if normals[a]@normals[b]<np.cos(np.deg2rad(feature_angle_deg)):sharp.add(e)
        if labels[a]!=labels[b]:locked.add(e)
    locked.update(sharp)
    locks=np.zeros(len(p),np.uint8)
    for a,b in locked:locks[[a,b]]=1
    result=[];out_labels=[];errors=[]
    for label in sorted(set(labels)):
        g,e=simplify_arrays(p,f[labels==label],vn,[.005]*3,locks,ratio,max_error_m)
        if not len(g):raise ValueError("Protected patch vanished")
        result.extend(g.tolist());out_labels.extend([int(label)]*len(g));errors.append(e)
    g=np.asarray(result,int);out_labels=np.asarray(out_labels)
    oe=defaultdict(list)
    for i,t in enumerate(g):
        if len(set(t))!=3:raise ValueError("Collapsed triangle")
        for a,b in zip(t,np.roll(t,-1)):oe[tuple(sorted((int(a),int(b))))].append(i)
    if not locked<=set(oe) or not set(np.flatnonzero(locks))<=set(g.ravel()):raise ValueError("Protected feature removed")
    for e in locked:
        if sorted(labels[edges[e]])!=sorted(out_labels[oe[e]]):raise ValueError("Protected feature adjacency changed")
    if _topology(f)!=_topology(g) or len({tuple(sorted(t)) for t in g})!=len(g):raise ValueError("Topology signature changed")
    old_seams={e for e,ii in edges.items() if labels[ii[0]]!=labels[ii[1]]}
    new_seams={e for e,ii in oe.items() if len(ii)==2 and out_labels[ii[0]]!=out_labels[ii[1]]}
    if old_seams!=new_seams:raise ValueError("Label boundary set changed")
    for label in sorted(set(labels)):
        if _topology(f[labels==label])!=_topology(g[out_labels==label]):raise ValueError("Label patch topology changed")
    used=np.unique(g);remap=np.full(len(p),-1,int);remap[used]=np.arange(len(used));v=p[used];t=remap[g]
    if overlaps(v,t)["pair_count"]:raise ValueError("Candidate has nonadjacent intersections")
    dist=_distance(p,f,p,g)
    if dist>max_sampled_distance_m:raise ValueError("Sampled surface budget exceeded")
    q=v[t];volume=float(np.einsum("ij,ij->i",q[:,0],np.cross(q[:,1],q[:,2])).sum()/6)
    volume_error=abs(volume-before["volume_m3"])/before["volume_m3"]
    if volume<=0 or volume_error>max_volume_error:raise ValueError("Volume budget exceeded")
    mesh=bpy.data.meshes.new(obj.name+".protected");out=None
    try:
        # Preserve original object frame and exact retained local positions.
        mesh.from_pydata([tuple(obj.data.vertices[int(i)].co) for i in used],[],t.tolist());mesh.update()
        if mesh.validate():raise ValueError("Candidate required mesh repair")
        for m in obj.data.materials:mesh.materials.append(m)
        for face in mesh.polygons:face.use_smooth=True
        out=bpy.data.objects.new(mesh.name,mesh);bpy.context.collection.objects.link(out);out.matrix_world=obj.matrix_world.copy()
        # Explicit protected edge sharpness retained for later normal generation.
        for e in mesh.edges:
            key=tuple(sorted(int(used[i]) for i in e.vertices))
            if key in sharp:e.use_edge_sharp=True
        bpy.context.view_layer.update()
        after=diagnostics(out)
        if after["nonmanifold_edges"] or after["degenerate_faces"] or after["volume_m3"]<=0:raise ValueError("Invalid candidate")
        return out,dict(before=len(f),after=len(g),protected_edges=len(locked),protected_vertices=int(locks.sum()),
                        max_sampled_distance_m=dist,relative_volume_error=volume_error,native_error_m=max(errors),label_boundary_edges=len(old_seams),label_topology_preserved=True,
                        face_labels=out_labels.tolist(),source_vertex_ids=used.tolist(),source_unchanged=True)
    except Exception:
        if out is not None:bpy.data.objects.remove(out,do_unlink=True)
        if mesh.users==0:bpy.data.meshes.remove(mesh)
        raise

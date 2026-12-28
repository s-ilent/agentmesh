"""Native editable Catmull-Clark cages with explicit crease controls."""
import bpy,numpy as np
from .core import diagnostics
from .mesh_inspect import evaluated,overlaps

def cage(name,vertices,faces,*,levels=2,creases=()):
    """Create closed all-quad cage with a live subdivision modifier.
    Creases are (vertex_a,vertex_b,weight) in Blender's 0..1 convention.
    """
    from .primitives import solid
    if type(levels) is not int or not 0<=levels<=5:raise ValueError("Invalid subdivision levels")
    p=np.asarray(vertices,float);f=np.asarray(faces)
    if p.ndim!=2 or p.shape[1]!=3 or not np.isfinite(p).all() or f.ndim!=2 or f.shape[1]!=4 or f.dtype.kind not in "iu" or not len(f) or np.any(f<0) or np.any(f>=len(p)) or len(f)*4**levels>250000:raise ValueError("Expected bounded closed quad cage")
    if len(np.unique(f))!=len(p) or any(len(set(row))!=4 for row in f):raise ValueError("Invalid quad cage incidence")
    ob=solid(name,p.tolist(),f.tolist(),smooth_faces=range(len(f)))
    try:
        lookup={tuple(sorted(e.vertices)):e.index for e in ob.data.edges}
        weights=np.zeros(len(lookup),np.float32);seen=set()
        for a,b,w in creases:
            if not isinstance(a,(int,np.integer)) or not isinstance(b,(int,np.integer)) or not np.isfinite(w) or not 0<=w<=1:raise ValueError("Invalid crease")
            key=tuple(sorted((a,b)))
            if key not in lookup or key in seen:raise ValueError("Unknown or duplicate crease")
            seen.add(key);weights[lookup[key]]=w
        if seen:
            attr=ob.data.attributes.new("crease_edge","FLOAT","EDGE");attr.data.foreach_set("value",weights)
        m=ob.modifiers.new("Editable Catmull-Clark","SUBSURF");m.subdivision_type="CATMULL_CLARK";m.levels=m.render_levels=levels
        bpy.context.view_layer.update()
        return ob
    except Exception:
        me=ob.data;bpy.data.objects.remove(ob,do_unlink=True)
        if me.users==0:bpy.data.meshes.remove(me)
        raise

def freeze(obj,*,levels=None,name=None):
    """Return validated static evaluated copy, leaving the editable cage.
    Local vertex coordinates, transform and material slots preserved.
    """
    if obj.type!="MESH" or obj.mode!="OBJECT" or len(obj.modifiers)!=1 or obj.modifiers[0].type!="SUBSURF" or obj.data.shape_keys:
        raise ValueError("Expected explicit subdivision cage")
    m=obj.modifiers[0];old=m.levels
    if levels is not None and (type(levels) is not int or not 0<=levels<=5 or len(obj.data.polygons)*4**levels>250000):raise ValueError("Invalid freeze level")
    mesh=None;out=None
    try:
        if levels is not None:m.levels=levels
        bpy.context.view_layer.update()
        e=obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
        mesh=bpy.data.meshes.new_from_object(e,preserve_all_data_layers=True,depsgraph=bpy.context.evaluated_depsgraph_get())
        out=bpy.data.objects.new(name or obj.name+".frozen",mesh);bpy.context.collection.objects.link(out);out.matrix_world=obj.matrix_world.copy()
        bpy.context.view_layer.update()
        d=diagnostics(out)
        if d["nonmanifold_edges"] or d["degenerate_faces"] or d["volume_m3"]<=0:raise ValueError("Invalid subdivided solid")
        p,f=evaluated(out)
        if overlaps(p,f)["pair_count"]:raise ValueError("Subdivision candidate has nonadjacent intersections")
        return out,d
    except Exception:
        if out is not None:bpy.data.objects.remove(out,do_unlink=True)
        if mesh is not None and mesh.users==0:bpy.data.meshes.remove(mesh)
        raise
    finally:
        m.levels=old;bpy.context.view_layer.update()


def branch_cage(name,vertices,edges,radii,*,root=0,levels=2):
    """Editable tree skeleton using native Skin and subdivision modifiers.

    Radii are two local skin radii per node, not final surface dimensions.
    Supports connected acyclic skeletons. Junction quality is a candidate,
    particularly at tight angles or short, thick branches.
    """
    p=np.asarray(vertices,float);e=np.asarray(edges);r=np.asarray(radii,float)
    if p.ndim!=2 or p.shape[1]!=3 or not 2<=len(p)<=512 or not np.isfinite(p).all() or e.shape!=(len(p)-1,2) or e.dtype.kind not in "iu" or np.any(e<0) or np.any(e>=len(p)) or r.shape!=(len(p),2) or not np.isfinite(r).all() or np.any(r<=0):
        raise ValueError("Expected finite tree skeleton and positive paired radii")
    if type(root) is not int or not 0<=root<len(p) or type(levels) is not int or not 0<=levels<=3:raise ValueError("Invalid root or subdivision level")
    adj=[set() for _ in p]
    for a,b in e:
        if a==b or b in adj[a] or np.linalg.norm(p[a]-p[b])<=1e-8:raise ValueError("Invalid branch edge")
        adj[a].add(b);adj[b].add(a)
    seen={root};stack=[root]
    while stack:
        i=stack.pop()
        for j in adj[i]-seen:seen.add(j);stack.append(j)
    if len(seen)!=len(p):raise ValueError("Branch skeleton not connected")
    mesh=bpy.data.meshes.new(name);mesh.from_pydata(p.tolist(),e.tolist(),[]);mesh.update()
    o=bpy.data.objects.new(name,mesh);bpy.context.collection.objects.link(o)
    try:
        m=o.modifiers.new("Editable branch skin","SKIN");m.use_smooth_shade=True
        skin=mesh.skin_vertices[0].data
        for i,d in enumerate(skin):d.radius=tuple(r[i]);d.use_root=i==root
        sub=o.modifiers.new("Organic smoothing","SUBSURF");sub.levels=sub.render_levels=levels
        bpy.context.view_layer.update()
        return o
    except Exception:
        bpy.data.objects.remove(o,do_unlink=True)
        if mesh.users==0:bpy.data.meshes.remove(mesh)
        raise

def freeze_branch(obj,*,name=None):
    """Freeze explicit Skin/Subsurf skeleton into a checked closed candidate."""
    if obj.type!="MESH" or obj.mode!="OBJECT" or [m.type for m in obj.modifiers]!=["SKIN","SUBSURF"]:raise ValueError("Expected branch cage")
    mesh=None;out=None
    try:
        e=obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
        mesh=bpy.data.meshes.new_from_object(e,depsgraph=bpy.context.evaluated_depsgraph_get())
        if len(mesh.polygons)>250000:raise ValueError("Branch output exceeds face budget")
        out=bpy.data.objects.new(name or obj.name+".frozen",mesh);bpy.context.collection.objects.link(out);out.matrix_world=obj.matrix_world.copy()
        bpy.context.view_layer.update();d=diagnostics(out)
        if d["nonmanifold_edges"] or d["degenerate_faces"] or d["volume_m3"]<=0:raise ValueError("Invalid branch solid")
        p,f=evaluated(out)
        if overlaps(p,f)["pair_count"]:raise ValueError("Branch candidate has nonadjacent triangle intersections")
        return out,d
    except Exception:
        if out is not None:bpy.data.objects.remove(out,do_unlink=True)
        if mesh is not None and mesh.users==0:bpy.data.meshes.remove(mesh)
        raise

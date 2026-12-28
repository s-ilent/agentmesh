"""Blender adapters: solid construction before unwrap; conservative LOD after unwrap."""
from collections import defaultdict, Counter
import math
import bpy, numpy as np
from mathutils.bvhtree import BVHTree
from .native import boolean_arrays,simplify_arrays

def _check(obj):
    if obj.type!="MESH" or obj.mode!="OBJECT" or obj.modifiers or obj.data.shape_keys:
        raise ValueError("Apply modifiers and shape keys before native operations")

def solid_boolean(obj,cutter,operation="DIFFERENCE",cut_material=None,name=None):
    """Non-destructive. Pre-UV only; retains source polygon material attribution.
    Returns a new object and provenance report. Inputs are unchanged."""
    for o in (obj,cutter):
        _check(o)
        if o.data.uv_layers or o.vertex_groups or o.data.has_custom_normals or o.data.color_attributes:
            raise ValueError("Boolean is pre-UV/pre-attribute only; explicitly prepare clean inputs")
        if o.matrix_world.to_3x3().determinant()<=0: raise ValueError("Apply mirrored/singular transforms first")
        if any(a.name not in {"position",".edge_verts",".corner_vert",".corner_edge","material_index","sharp_face","sharp_edge"} and not a.name.startswith((".select_",".hide_")) for a in o.data.attributes):raise ValueError("Unsupported mesh attribute: "+str([a.name for a in o.data.attributes]))
    def extract(o):
        o.data.calc_loop_triangles()
        return ([tuple(o.matrix_world@v.co) for v in o.data.vertices],
          [tuple(t.vertices) for t in o.data.loop_triangles],
          [t.polygon_index for t in o.data.loop_triangles])
    v,t,side,face,back,vol=boolean_arrays(extract(obj),extract(cutter),operation)
    if not len(t):raise ValueError("Empty boolean result; inputs unchanged")
    materials=[]
    assignments=[]
    for s,f,b in zip(side,face,back):
        o=(obj,cutter)[int(s)]
        if not 0<=f<len(o.data.polygons):raise RuntimeError("Invalid polygon provenance")
        idx=o.data.polygons[int(f)].material_index
        material=cut_material if s==1 and operation=="DIFFERENCE" and cut_material is not None else (o.data.materials[idx] if idx<len(o.data.materials) else None)
        if material not in materials:materials.append(material)
        assignments.append(materials.index(material))
    if None in materials and len(materials)>1:raise ValueError("Mixed assigned and unassigned materials")
    mesh=bpy.data.meshes.new(name or obj.name+"_boolean")
    mesh.from_pydata(v.tolist(),[],t.tolist());mesh.update()
    if mesh.validate():bpy.data.meshes.remove(mesh);raise RuntimeError("Invalid reconstructed solid")
    for material in materials:
        if material is not None:mesh.materials.append(material)
    for i,p in enumerate(mesh.polygons):p.material_index=assignments[i]
    for key,values in (("agentmesh_source_side",side),("agentmesh_source_face",face),("agentmesh_backside",back)):
        a=mesh.attributes.new(key,"INT","FACE");a.data.foreach_set("value",np.asarray(values,np.int32))
    new=bpy.data.objects.new(mesh.name,mesh);bpy.context.collection.objects.link(new)
    return new,{"volume_m3":vol,"triangles":len(t),"source_faces":dict(Counter(map(int,side))),"backside_faces":int(back.sum())}

def _edges(faces):
    d=defaultdict(list)
    for face in faces:
        a,b,c=map(int,face)
        for x,y in ((a,b),(b,c),(c,a)):d[tuple(sorted((x,y)))].append((x,y))
    return d

def _topology(faces):
    d=_edges(faces); adjacent=defaultdict(set)
    for a,b in d:adjacent[a].add(b);adjacent[b].add(a)
    remaining=set(adjacent);components=0
    while remaining:
        components+=1;stack=[remaining.pop()]
        while stack:
            for n in adjacent[stack.pop()] & remaining:remaining.remove(n);stack.append(n)
    return {"components":components,"boundary_edges":sum(len(x)==1 for x in d.values()),"nonmanifold_edges":sum(len(x)>2 or (len(x)==2 and x[0]==x[1]) for x in d.values()),"euler":len(adjacent)-len(d)+len(faces)}

def _distance(a_v,a_f,b_v,b_f):
    """Sample vertices, edge midpoints and triangle centroids in both directions."""
    def directed(v,f,q,g):
        tree=BVHTree.FromPolygons(q.tolist(),g.tolist(),all_triangles=True)
        used=np.unique(f);tri=v[f]
        points=np.concatenate((v[used],tri.mean(axis=1),(tri+np.roll(tri,1,axis=1)).reshape(-1,3)*.5))
        ds=[]
        for p in points:
            hit=tree.find_nearest(p)
            if hit[0] is None:raise RuntimeError("Empty BVH")
            ds.append(hit[3])
        return max(ds,default=0)
    return max(directed(a_v,a_f,b_v,b_f),directed(b_v,b_f,a_v,a_f))

def lod_mesh(obj,ratio=.5,max_error_m=.0001, max_sampled_distance_m=.0002,name=None,uv_weight_m=.02,normal_weight_m=.005):
    """No vertex relocation. Preserve split normals, UV layers, material and group boundaries.
    Explicitly refuses unsupported attributes; output is a candidate, not bake/mip signoff."""
    _check(obj)
    if obj.matrix_world.to_3x3().determinant()<=0:raise ValueError("Apply mirrored/singular transforms first")
    if not 1<=len(obj.data.uv_layers)<=2:raise ValueError("Expected UV0 and optional UV1")
    mesh=obj.data;mesh.calc_loop_triangles()
    names=[u.name for u in mesh.uv_layers]
    allowed={"position",".edge_verts",".corner_vert",".corner_edge","material_index","sharp_face","sharp_edge","custom_normal"}|set(names)|{".uv_select_vert_"+n for n in names}|{".uv_select_edge_"+n for n in names}|{".uv_pin_"+n for n in names}
    # Internal Blender selection/hide flags are not asset semantics.
    if any(a.name not in allowed and not a.name.startswith((".select_",".hide_")) for a in mesh.attributes):raise ValueError("Unsupported mesh attribute: "+str([a.name for a in mesh.attributes if a.name not in allowed]))
    if any(m is None for m in mesh.materials):raise ValueError("Empty material slot")
    verts=np.array([tuple(obj.matrix_world@v.co) for v in mesh.vertices],float)
    local=np.array([tuple(v.co) for v in mesh.vertices],float)
    norms=mesh.corner_normals
    keys={}; records=[]; groups=defaultdict(list); by_vert=defaultdict(set)
    for tri in mesh.loop_triangles:
        row=[]
        for l in tri.loops:
            vi=mesh.loops[l].vertex_index
            norm=tuple(norms[l].vector)
            uv=tuple(x for u in mesh.uv_layers for x in u.data[l].uv)
            key=(vi,tri.material_index,*norm,*uv)
            if key not in keys:
                keys[key]=len(records);records.append((vi,norm,uv))
            i=keys[key];row.append(i);by_vert[vi].add(i)
        groups[tri.material_index].append(row)
    source=np.array([tuple(t.vertices) for t in mesh.loop_triangles],int)
    ids=np.array([r[0] for r in records],int);pos=verts[ids]
    attrs=np.array([(*r[1],*r[2]) for r in records],np.float32)
    lock=np.zeros(len(records),np.uint8)
    protected=set(v for v,s in by_vert.items() if len(s)>1)
    # Protect coincident disconnected vertices, boundaries and vertex-group transitions.
    coincident=defaultdict(list)
    for vi,p in enumerate(verts):coincident[tuple(p)].append(vi)
    protected.update(v for g in coincident.values() if len(g)>1 for v in g)
    edge_map=_edges(source)
    signatures=[tuple(sorted((g.group,round(g.weight,7)) for g in v.groups)) for v in mesh.vertices]
    for (a,b),inc in edge_map.items():
        if len(inc)!=2 or signatures[a]!=signatures[b]:protected.update((a,b))
    if any(len(x)>2 or (len(x)==2 and x[0]==x[1]) for x in edge_map.values()):raise ValueError("Non-manifold input")
    protected_edges={e for e in edge_map if set(e)<=protected}
    for v in protected:
        for i in by_vert[v]:lock[i]=1
    result=[]; materials=[]; errors=[]
    for material,faces in sorted(groups.items()):
        f,e=simplify_arrays(pos,np.array(faces),attrs,[normal_weight_m]*3+[uv_weight_m]*(len(names)*2),lock,ratio,max_error_m)
        if not len(f):raise RuntimeError("Material vanished")
        result.extend(f.tolist());materials.extend([material]*len(f));errors.append(e)
    result=np.array(result,int); geo=ids[result]
    if any(len(set(row))!=3 for row in geo):raise RuntimeError("Degenerate index triangle")
    out_edges=_edges(geo)
    if not protected_edges<=set(out_edges) or not set(np.flatnonzero(lock))<=set(result.flat):raise RuntimeError("Protected seam changed")
    if _topology(source)!=_topology(geo):raise RuntimeError("Topology signature changed")
    if len({tuple(sorted(t)) for t in geo})!=len(geo):raise RuntimeError("Duplicate triangles")
    distance=_distance(verts,source,verts,geo)
    if distance>max_sampled_distance_m:raise RuntimeError(f"Sampled geometry error {distance} exceeds budget")
    used=sorted(set(geo.flat));remap={v:i for i,v in enumerate(used)}
    newmesh=bpy.data.meshes.new(name or obj.name+"_meshopt")
    newmesh.from_pydata(local[used].tolist(),[],[[remap[v] for v in t] for t in geo]);newmesh.update()
    if newmesh.validate():bpy.data.meshes.remove(newmesh);raise RuntimeError("Mesh validation changed output")
    for mat in mesh.materials:newmesh.materials.append(mat)
    for j,n in enumerate(names):
        u=newmesh.uv_layers.new(name=n)
        for p,row in zip(newmesh.polygons,result):
            for l,r in zip(p.loop_indices,row):u.data[l].uv=records[r][2][2*j:2*j+2]
        u.active_render=mesh.uv_layers[n].active_render
    newmesh.uv_layers.active_index=mesh.uv_layers.active_index
    cn=[]
    for p,row,material in zip(newmesh.polygons,result,materials):
        p.material_index=material;p.use_smooth=True
        cn.extend(records[r][1] for r in row)
    newmesh.normals_split_custom_set(cn)
    new=bpy.data.objects.new(newmesh.name,newmesh);bpy.context.collection.objects.link(new);new.matrix_world=obj.matrix_world.copy()
    for g in obj.vertex_groups:
        vg=new.vertex_groups.new(name=g.name)
        for idx,old in enumerate(used):
            for gi,weight in signatures[old]:
                if gi==g.index:vg.add([idx],weight,"REPLACE")
    return new,{"triangles_before":len(source),"triangles_after":len(geo),"status":"reduced_candidate" if len(geo)<len(source) else "no_reduction","target_ratio":ratio,"achieved_ratio":len(geo)/len(source),"protected_vertices":len(protected),"protected_edges":len(protected_edges),"split_vertices":len(records),"combined_error_m":max(errors),"sampled_distance_m":distance,"topology":_topology(geo)}

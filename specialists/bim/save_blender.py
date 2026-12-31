"""Build native Blender collections from validated IFC geometry and reopen."""
import json, sys
from pathlib import Path
import bpy
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from agentmesh.architectural_finish import resolve_profiles
sys.path.insert(0,str(Path(__file__).resolve().parent))
from finish_blender import make_finish
out=Path(sys.argv[sys.argv.index("--")+1])
records=json.loads((out/"meshes.json").read_text())
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
scene.unit_settings.system="METRIC"
collections={}
materials={}
profile_path=out/"material_profiles.json"
profiles=json.loads(profile_path.read_text()) if profile_path.exists() else resolve_profiles()
multilevel="levels" in json.loads((out/"validation.json").read_text())
for record in records:
    role=record["kind"] if not multilevel else f"{record['level']:g} m | {record['kind']}"
    if role not in collections:
        col=bpy.data.collections.new(role.title());scene.collection.children.link(col);collections[role]=col
    mesh=bpy.data.meshes.new(record["name"])
    mesh.from_pydata(record["vertices"],[],record["faces"]);mesh.update()
    obj=bpy.data.objects.new(record["name"],mesh);collections[role].objects.link(obj)
    for key in ("guid","ifc_class","kind","material"):obj["bim_"+key]=record[key]
    if "component_id" in record:obj["component_id"]=record["component_id"]
    name=record["material"]
    if name not in materials:
        if name not in profiles:raise ValueError("Unknown BIM material: "+str(name))
        materials[name]=make_finish(name,profiles[name])
    mesh.materials.append(materials[name])
    uv=mesh.uv_layers.new(name="UVMap")
    profile=record.get("profile_uv")
    if profile:
        from mathutils.kdtree import KDTree
        kd=KDTree(len(profile["vertices"]))
        for i,v in enumerate(profile["vertices"]):kd.insert(v,i)
        kd.balance()
        match=[]
        for v in mesh.vertices:
            _,i,d=kd.find(v.co)
            if d>2e-6:raise ValueError("Profile vertex changed during IFC readback "+obj.name)
            match.append(i)
        obj["bim_profile_uv"]=True
        obj["bim_profile_uv_count"]=0
    for face in mesh.polygons:
        if profile:
            ids=[match[mesh.loops[i].vertex_index] for i in face.loop_indices]
            k=profile["ring_size"];n=len(profile["vertices"])//k
            rings={i//k for i in ids};cols={i%k for i in ids}
            if len(rings)>1:
                for loop,i in zip(face.loop_indices,ids):
                    u,v=profile["uv"][i]
                    if profile["closed"] and 0 in rings and n-1 in rings and i//k==0:
                        u=profile["end_u"][i%k]
                    for contour in profile.get("contours",[dict(start=0,end=k,perimeter=profile["perimeter"])]):
                        start,end=contour["start"],contour["end"]
                        if start in cols and end-1 in cols and i%k==start:
                            v=contour["perimeter"]
                    if "edge_uv" in profile:
                        a,b=sorted(cols)
                        v=profile["edge_uv"][f"{a}:{b}"][int(i%k==b)]
                    uv.data[loop].uv=(u,v)
                    obj["bim_profile_uv_count"]+=1
                continue
        # XY across every horizontal surface, metric wall tangent and Z
        # across every vertical face (including irregular diagonal walls).
        from mathutils import Vector
        n=face.normal
        horizontal=abs(n.z)>1-1e-7
        tangent=Vector((1,0,0)) if horizontal else Vector((-n.y,n.x,0)).normalized()
        if tangent.x<-.00001 or (abs(tangent.x)<.00001 and tangent.y<0):tangent=-tangent
        if horizontal:
            axis=Vector((0,1,0))
        elif abs(n.z)<1e-7:
            axis=Vector((0,0,1))
        else:
            # Real slope-plane distance, not foreshortened XY or vertical Z.
            axis=n.cross(tangent).normalized()
            if axis.z<0:axis=-axis
        for i in face.loop_indices:
            co=mesh.vertices[mesh.loops[i].vertex_index].co;uv.data[i].uv=(co.dot(tangent),co.dot(axis))
path=out/"building.blend"
bpy.ops.wm.save_as_mainfile(filepath=str(path),compress=True)
bpy.ops.wm.open_mainfile(filepath=str(path))
for record in records:
    obj=bpy.data.objects[record["name"]]
    if obj["bim_guid"]!=record["guid"] or len(obj.data.vertices)!=len(record["vertices"]) or len(obj.data.polygons)!=len(record["faces"]):
        raise ValueError("Native scene differs from validated IFC: "+obj.name)
    if any(max(abs(a-b) for a,b in zip(v.co,src))>2e-6 for v,src in zip(obj.data.vertices,record["vertices"])):
        raise ValueError("Native scene coordinates changed: "+obj.name)
    if any(list(p.vertices)!=src for p,src in zip(obj.data.polygons,record["faces"])):
        raise ValueError("Native scene topology changed: "+obj.name)
    profile=record.get("profile_uv")
    if profile:
        # Re-evaluate stored sweep coordinates on the reopened IFC-derived
        # mesh, including the explicitly designated perimeter/loop seams.
        from mathutils.kdtree import KDTree
        kd=KDTree(len(profile["vertices"]))
        for i,v in enumerate(profile["vertices"]):kd.insert(v,i)
        kd.balance()
        match=[kd.find(v.co)[1] for v in obj.data.vertices]
        k=profile["ring_size"];n=len(profile["vertices"])//k;verified=0
        for face in obj.data.polygons:
            ids=[match[obj.data.loops[i].vertex_index] for i in face.loop_indices]
            rings={i//k for i in ids};cols={i%k for i in ids}
            if len(rings)==1:continue
            for loop,i in zip(face.loop_indices,ids):
                u,v=profile["uv"][i]
                if profile["closed"] and 0 in rings and n-1 in rings and i//k==0:u=profile["end_u"][i%k]
                for contour in profile.get("contours",[dict(start=0,end=k,perimeter=profile["perimeter"])]):
                    start,end=contour["start"],contour["end"]
                    if start in cols and end-1 in cols and i%k==start:v=contour["perimeter"]
                if "edge_uv" in profile:
                    a,b=sorted(cols)
                    v=profile["edge_uv"][f"{a}:{b}"][int(i%k==b)]
                actual=obj.data.uv_layers.active.data[loop].uv
                if max(abs(actual[0]-u),abs(actual[1]-v))>2e-6:
                    raise ValueError("Joined profile UV changed on native reopen "+obj.name)
                verified+=1
        if verified!=obj.get("bim_profile_uv_count"):raise ValueError("Incomplete native profile UV verification")
report=json.loads((out/"validation.json").read_text());report["native_reopen"]="passed"
report["native_material_roles"]=sorted(materials)
for role in materials:
    mat=bpy.data.materials[role]
    if mat.get("bim_finish_role")!=role:raise ValueError("Missing native finish role "+role)
    tile=profiles[role].get("tile")
    if tile and any(abs(a-b)>1e-6 for a,b in zip(mat["bim_tile_size_m"],tile["size_m"])):
        raise ValueError("Native tile dimensions changed "+role)
(out/"validation.json").write_text(json.dumps(report,indent=2))

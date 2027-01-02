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
# Preserve evaluated world geometry at the initial pose. One reusable
# parent per door controls all moving meshes, including hinge knuckles.
import math,hashlib
from mathutils import Vector,Matrix
controllers={}
fold_groups={}
from agentmesh.articulation import motion_pose,fold_driver_expressions,path_driver_expressions
for record in records:
    motion=record.get("door_motion")
    if not motion:continue
    key=motion["id"]
    if key not in controllers:
        name="Door pivot "+hashlib.sha1(key.encode()).hexdigest()[:12]
        pivot=bpy.data.objects.new(name,None);scene.collection.objects.link(pivot)
        pivot.empty_display_type="PLAIN_AXES";pivot.empty_display_size=.12
        pivot.location=motion["pivot"];pivot.rotation_mode="XYZ"
        pivot["bim_door_id"]=key;pivot["bim_motion_kind"]=motion.get("kind","rotate")
        pivot["bim_open_position"]=motion["pivot"]
        pivot["bim_motion_group"]=motion.get("group",key)
        pivot.lock_scale=(True,True,True)
        if motion.get("kind")=="translate":
            pivot["close_delta_m"]=motion["close_delta_m"]
            pivot.lock_rotation=(True,True,True)
            pivot.lock_location=tuple(abs(v)<1e-9 for v in motion["close_delta_m"])
        elif motion.get("kind") in ("fold","path"):
            pivot["bim_fold_motion" if motion["kind"]=="fold" else "bim_path_motion"]=json.dumps(motion)
            pivot.lock_location=(True,True,True);pivot.lock_rotation=(True,True,True)
            group=motion["group"]
            if group not in fold_groups:
                control=bpy.data.objects.new(("Folding control " if motion["kind"]=="fold" else "Movable wall control ")+hashlib.sha1(group.encode()).hexdigest()[:12],None)
                scene.collection.objects.link(control)
                control["bim_fold_group"]=group
                control["closed_fraction"]=0.
                control.id_properties_ui("closed_fraction").update(min=0.,max=1.,
                    description="0 = parked, 1 = closed; all panels move together")
                control.empty_display_size=.15
                control.lock_location=control.lock_rotation=control.lock_scale=(True,True,True)
                fold_groups[group]=control
            control=fold_groups[group]
            pivot.parent=control
            for (path,index),expression in zip((("location",0),("location",1),("rotation_euler",2)),
                                               (fold_driver_expressions(motion) if motion["kind"]=="fold" else path_driver_expressions(motion))):
                driver=pivot.driver_add(path,index).driver
                driver.type="SCRIPTED"
                variable=driver.variables.new();variable.name="f";variable.type="SINGLE_PROP"
                target=variable.targets[0];target.id=control;target.data_path='["closed_fraction"]'
                driver.expression=expression
        else:
            pivot["close_delta_rad"]=motion["close_delta_rad"]
            pivot.lock_location=(True,True,True);pivot.lock_rotation=(True,True,False)
            constraint=pivot.constraints.new("LIMIT_ROTATION")
            constraint.owner_space="LOCAL";constraint.use_limit_x=True;constraint.use_limit_y=True
            constraint.use_limit_z=True;constraint.min_z=min(0.,motion["close_delta_rad"])
            constraint.max_z=max(0.,motion["close_delta_rad"]);constraint.use_transform_limit=True
        controllers[key]=pivot
        bpy.context.view_layer.update()
    pivot=controllers[key];obj=bpy.data.objects[record["name"]]
    # Store moving mesh vertices relative to the true pivot, not world
    # coordinates with an inverse-parent compensation. FBX/glTF export
    # then has a useful local origin for interaction in other engines.
    obj.data.transform(Matrix.Translation(-Vector(motion["pivot"])))
    obj.parent=pivot;obj.matrix_parent_inverse=Matrix.Identity(4)
    obj.location=(0,0,0)
    obj["bim_door_id"]=key
bpy.context.view_layer.update()
# Native light objects use the same portable Z-up placement descriptors.
light_path=out/"architectural_lights.json"
lights=json.loads(light_path.read_text())["lights"] if light_path.exists() else []
if lights:
    col=bpy.data.collections.new("Architectural lighting");scene.collection.children.link(col)
    for item in lights:
        data=bpy.data.lights.new(item["id"],"SPOT" if item.get("spot") else "AREA")
        data.energy=item["watts"];data.color=item["color"]
        if item.get("spot"):
            data.spot_size=math.radians(55);data.spot_blend=.3;data.shadow_soft_size=.02
        else:
            data.shape="RECTANGLE";data.size,data.size_y=item["size_m"]
        obj=bpy.data.objects.new(item["id"],data);col.objects.link(obj)
        u,v=item["axis"];direction=1 if item["direction"]=="down" else -1
        obj.rotation_euler=Matrix(((u,-v*direction,0),(v,u*direction,0),(0,0,direction))).to_euler()
        obj.location=item["position"];obj["bim_light_id"]=item["id"]
path=out/"building.blend"
bpy.ops.wm.save_as_mainfile(filepath=str(path),compress=True)
bpy.ops.wm.open_mainfile(filepath=str(path))
for item in lights:
    obj=bpy.data.objects[item["id"]]
    expected=Vector((0,0,-1 if item["direction"]=="down" else 1))
    if (obj.get("bim_light_id")!=item["id"] or (obj.location-Vector(item["position"])).length>4e-6
            or (obj.rotation_euler.to_matrix()@Vector((0,0,-1))-expected).length>4e-6
            or abs(obj.data.energy-item["watts"])>max(1e-5,item["watts"]*1e-6)):
        raise ValueError("Native light placement changed on reopen")
for record in records:
    obj=bpy.data.objects[record["name"]]
    if obj["bim_guid"]!=record["guid"] or len(obj.data.vertices)!=len(record["vertices"]) or len(obj.data.polygons)!=len(record["faces"]):
        raise ValueError("Native scene differs from validated IFC: "+obj.name)
    if any(max(abs(a-b) for a,b in zip(obj.matrix_world@v.co,src))>4e-6 for v,src in zip(obj.data.vertices,record["vertices"])):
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
        match=[kd.find(obj.matrix_world@v.co)[1] for v in obj.data.vertices]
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
# Verify the actual reopened hierarchy and motion at three poses; restore
# the validated open pose before leaving the native scene.
motion_checks=0
for pivot in [o for o in bpy.context.scene.objects if o.type=="EMPTY" and "bim_door_id" in o]:
    key=pivot["bim_door_id"];members=[r for r in records if r.get("door_motion",{}).get("id")==key]
    center=Vector(pivot["bim_open_position"])
    meta=members[0]["door_motion"]
    fractions={0.,.5,1.}
    if meta.get("kind")=="path":
        fractions.update((a[0]+b[0])/2 for a,b in zip(meta["keys"],meta["keys"][1:]))
    for f in sorted(fractions):
        position,angle=motion_pose(meta,f)
        delta=Vector(position)-center
        if pivot["bim_motion_kind"] in ("fold","path"):
            pivot.parent["closed_fraction"]=f;pivot.parent.update_tag()
        else:
            pivot.location=position;pivot.rotation_euler.z=angle
        bpy.context.view_layer.update()
        R=Matrix.Rotation(angle,3,"Z")
        for row in members:
            obj=bpy.data.objects[row["name"]]
            if obj.parent!=pivot:raise ValueError("Missing door pivot parent")
            for vertex,source in zip(obj.data.vertices,row["vertices"]):
                expected=center+R@(Vector(source)-center)+delta
                if (obj.matrix_world@vertex.co-expected).length>8e-6:
                    raise ValueError("Door pivot transform changed on native reopen")
                motion_checks+=1
    if pivot["bim_motion_kind"] in ("fold","path"):
        pivot.parent["closed_fraction"]=0.;pivot.parent.update_tag()
    else:
        pivot.rotation_euler.z=0.;pivot.location=center
bpy.context.view_layer.update()
report=json.loads((out/"validation.json").read_text());report["native_reopen"]="passed"
report["native_architectural_lights"]=len(lights)
report["native_door_motion_vertex_checks"]=motion_checks
report["native_material_roles"]=sorted(materials)
for role in materials:
    mat=bpy.data.materials[role]
    if mat.get("bim_finish_role")!=role:raise ValueError("Missing native finish role "+role)
    tile=profiles[role].get("tile")
    if tile and any(abs(a-b)>1e-6 for a,b in zip(mat["bim_tile_size_m"],tile["size_m"])):
        raise ValueError("Native tile dimensions changed "+role)
(out/"validation.json").write_text(json.dumps(report,indent=2))

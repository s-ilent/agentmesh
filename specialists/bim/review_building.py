"""Review actual native scene and validate walkable paths by mesh ray casts."""
import bpy,json,sys,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from agentmesh.architectural_detail import StairFrame
from mathutils import Vector
from mathutils.bvhtree import BVHTree
out=Path(sys.argv[sys.argv.index("--")+1])
bpy.ops.wm.open_mainfile(filepath=str(out/"building.blend"))
scene=bpy.context.scene
levels=json.loads((out/"resolved_recipe.json").read_text())
report=json.loads((out/"validation.json").read_text())
# Build native BVHs, excluding transparent door/window panes only where
# actual apertures are meant to remain open (glass remains an obstacle).
verts=[];faces=[];face_materials=[]
for o in scene.objects:
    if o.type!="MESH":continue
    offset=len(verts)
    verts.extend([o.matrix_world@v.co for v in o.data.vertices])
    faces.extend([tuple(offset+i for i in f.vertices) for f in o.data.polygons])
    face_materials.extend([o.get("bim_material")]*len(o.data.polygons))
tree=BVHTree.FromPolygons(verts,faces,all_triangles=True)
checks=[]
def free(origin,direction,length,label):
    hit=tree.ray_cast(Vector(origin),Vector(direction),length)
    if hit[0] is not None:raise ValueError(f"{label} obstruction {tuple(hit[0])}")
    checks.append(label)
for l in levels:
    z=l["elevation"];t=l["wall_thickness"]
    for a in l["apertures"]:
        if a["assembly"]!="door":continue
        (x,y),(X,Y)=a["segment"];v=Vector((X-x,Y-y,0)).normalized()
        normal=Vector((-v.y,v.x,0))
        local_t=a.get("wall_thickness",t)
        A,C=a.get("open_passage_fraction",[0.,1.])
        for f in (A+(C-A)*.16,A+(C-A)*.5,A+(C-A)*.84):
            for height in (.15,1.1,2.0):
                p=Vector((x+(X-x)*f,y+(Y-y)*f,z+height))-normal*(local_t/2+.07)
                free(p,normal,local_t+.14,a["name"])
    for atrium in l.get("atrium_clearance_samples",[]):
        for xy in atrium["xy"]:
            p=Vector((*xy,z+.02))
            if tree.ray_cast(p,Vector((0,0,-1)),.04)[0] is None:
                raise ValueError("missing atrium floor "+str(tuple(p)))
            free(p,(0,0,1),atrium["clear_to"]-p.z,atrium["name"]+" vertical clearance")
    for sample in [*l.get("door_frame_samples",[]),*l.get("rail_web_samples",[]),*l.get("window_grid_samples",[])]:
        hit=tree.ray_cast(Vector(sample["origin"]),Vector(sample["direction"]),sample["distance"])
        if hit[0] is None or (hit[0]-Vector(sample["target"])).length>3e-5 or face_materials[hit[2]]!="Frame":
            raise ValueError(sample["name"]+": seated frame or continuous channel web mismatch")
        checks.append(sample["name"]+" frame/web")
    for sample in l.get("wall_face_samples",[]):
        hit=tree.ray_cast(Vector(sample["origin"]),Vector(sample["direction"]),sample["distance"])
        if hit[0] is None or (hit[0]-Vector(sample["target"])).length>3e-5 or face_materials[hit[2]]!=sample["expected"]:
            raise ValueError(sample["name"]+": resolved wall face mismatch")
        checks.append(sample["name"]+" wall thickness")
    for sample in l.get("partition_glass_samples",[]):
        hit=tree.ray_cast(Vector(sample["origin"]),Vector(sample["direction"]),sample["distance"])
        if hit[0] is None or face_materials[hit[2]]!="Glass":
            raise ValueError(sample["name"]+": interior partition glass missing or obstructed")
        checks.append(sample["name"]+" partition glazing")
    for sample in l.get("screen_samples",[]):
        origin=Vector(sample["origin"])
        hit=tree.ray_cast(origin,Vector(sample["direction"]),abs(sample["target"]-origin.z)+.04)
        if hit[0] is None or abs(hit[0].z-sample["target"])>3e-5 or face_materials[hit[2]]!=sample["expected"]:
            raise ValueError(sample["name"]+": screen top mismatch")
        checks.append(sample["name"]+" partition")
    for sample in l.get("fitout_samples",[]):
        origin=Vector(sample["origin"])
        if sample["expected"] is None:
            if sample.get("check_floor",True) and tree.ray_cast(origin,Vector((0,0,-1)),.04)[0] is None:
                raise ValueError(sample["name"]+": unsupported standing access")
            free(origin,Vector(sample["direction"]),sample["distance"],sample["name"])
        else:
            hit=tree.ray_cast(origin,Vector(sample["direction"]),abs(sample["target"]-origin.z)+.04)
            if hit[0] is None or abs(hit[0].z-sample["target"])>3e-5 or face_materials[hit[2]]!=sample["expected"]:
                raise ValueError(sample["name"]+": fitout surface mismatch")
            checks.append(sample["name"])
    for ray in l.get("network_air_rays",[]):
        free(ray["origin"],ray["direction"],ray["distance"],ray["name"]+" duct air path")
    for sample in l.get("network_surface_samples",[]):
        origin=Vector(sample["origin"])
        hit=tree.ray_cast(origin,Vector(sample["direction"]),abs(sample["target"]-origin.z)+.04)
        if hit[0] is None or abs(hit[0].z-sample["target"])>3e-5 or face_materials[hit[2]]!=sample["expected"]:
            raise ValueError(sample["name"]+": terminal surface mismatch")
        checks.append(sample["name"]+" ceiling terminal")
    for sample in l.get("access_floor_samples",[]):
        origin=Vector((*sample["xy"],sample["target"]+.10))
        hit=tree.ray_cast(origin,Vector((0,0,-1)),.15)
        if hit[0] is None or abs(hit[0].z-sample["target"])>3e-5 or face_materials[hit[2]]!=sample["expected"]:
            raise ValueError("Access floor flush surface mismatch")
        checks.append("Access floor")
    for sample in l.get("service_samples",[]):
        origin=Vector((*sample["xy"],sample["origin_z"]))
        target=sample["target_z"]
        hit=tree.ray_cast(origin,Vector(sample["direction"]),abs(target-origin.z)+.04)
        if hit[0] is None or abs(hit[0].z-target)>3e-5 or face_materials[hit[2]]!=sample["expected"]:
            raise ValueError(sample["name"]+": service surface ray failed "+str(tuple(origin)))
        checks.append(sample["name"]+" service")
    for sample in [*l.get("roof_glazing_samples",[]),*l.get("corner_curtain_samples",[])]:
        hit=tree.ray_cast(Vector(sample["origin"]),Vector(sample["direction"]),sample["distance"])
        if hit[0] is None or face_materials[hit[2]]!=sample["expected"]:
            raise ValueError(sample["name"]+": glazing ray failed")
        checks.append(sample["name"]+" glazing")
    for sample in l.get("open_roof_samples",[]):
        p=Vector((*sample["xy"],sample["origin_z"]))
        hit=tree.ray_cast(p,Vector((0,0,1)),sample["target_z"]-p.z+.05)
        if (hit[0] is None or abs(hit[0].z-sample["target_z"])>2e-5 or
                face_materials[hit[2]]!=sample["expected"]):
            raise ValueError(sample["name"]+": open roof blocked or missing")
        checks.append(sample["name"]+" exposed ceiling")
    for sample in l.get("roof_detail_samples",[]):
        origin=Vector((*sample["xy"],sample["origin_z"]))
        target=sample["target_z"]
        hit=tree.ray_cast(origin,Vector(sample["direction"]),abs(target-origin.z)+.04)
        if hit[0] is None or abs(hit[0].z-target)>3e-5 or face_materials[hit[2]]!=sample["expected"]:
            raise ValueError(sample["name"]+": "+sample["expected"]+" roof detail ray failed")
        checks.append(sample["name"]+" "+sample["expected"])
    for sample in l.get("roof_seam_samples",[]):
        p=Vector((*sample["xy"],sample["top"]+.20))
        hit=tree.ray_cast(p,Vector((0,0,-1)),.45)
        if hit[0] is None or abs(hit[0].z-sample["top"])>2e-5 or face_materials[hit[2]]!=sample.get("expected","PitchedRoof"):
            raise ValueError(sample["name"]+": "+sample["kind"]+" seam mismatch")
        checks.append(sample["name"]+" "+sample["kind"]+" seam")
    for sample in l.get("pitched_roof_samples",[]):
        p=Vector((*sample["xy"],sample["top"]+.25))
        hit=tree.ray_cast(p,Vector((0,0,-1)),.5)[0]
        if hit is None or abs(hit.z-sample["top"])>2e-5:
            raise ValueError(sample["name"]+": roof surface height mismatch")
        checks.append(sample["name"]+" roof surface")
    for xy in l.get("canopy_approach_samples",[]):
        p=Vector((*xy,z+.02))
        if tree.ray_cast(p,Vector((0,0,-1)),.04)[0] is None:
            raise ValueError("missing canopy approach slab "+str(tuple(p)))
        free(p,(0,0,1),2.20,"canopy approach headroom")
    for s in l.get("stairs",[]):
        frame=StairFrame(tuple(s["origin"]),s.get("heading_deg",0))
        going=s["run"]/s["steps"];riser=s["rise"]/s["steps"]
        base=z+s.get("base_offset",0.)
        for i in range(s["steps"]):
            for f in (.2,.5,.8):
                p=Vector((*frame.xy((i+.5)*going,f*s["width"]),base+(i+1)*riser+.015))
                hit=tree.ray_cast(p,Vector((0,0,-1)),.03)
                if hit[0] is None:raise ValueError("missing stair tread "+str(tuple(p)))
                free(p,(0,0,1),2.05,"stair headroom")
        # actual upper landing support
        p=Vector((*frame.xy(s["run"]+.55,s["width"]*.5),base+s["rise"]+.02))
        if tree.ray_cast(p,Vector((0,0,-1)),.04)[0] is None:raise ValueError("missing landing")
        free(p,(0,0,1),2.05,"landing headroom")
    for landing in l.get("stair_landings",[]):
        for xy in landing["samples"]:
            p=Vector((*xy,z+landing["base_offset"]+.02))
            if tree.ray_cast(p,Vector((0,0,-1)),.04)[0] is None:
                raise ValueError("missing intermediate landing "+str(tuple(p)))
            free(p,(0,0,1),2.05,landing["name"]+" turn headroom")
# Verify all native horizontal finish UV coordinates against world XY.
uv_checks=0
for o in scene.objects:
    if o.type!="MESH" or o.get("bim_material") not in ("Floor","Inset","Paving"):continue
    for f in o.data.polygons:
        if abs(f.normal.z)<.9:continue
        for i in f.loop_indices:
            v=o.data.vertices[o.data.loops[i].vertex_index].co
            uv=o.data.uv_layers.active.data[i].uv
            if max(abs(uv[0]-v.x),abs(uv[1]-v.y))>2e-6:raise ValueError("Tile phase "+o.name)
            uv_checks+=1
report["native_clearance_samples"]=len(checks)
report["native_finish_uv_samples"]=uv_checks
roof_edges=0
for o in scene.objects:
    if o.type!="MESH" or o.get("bim_kind")!="pitched_roof":continue
    mesh=o.data
    layer=mesh.uv_layers.active
    for face in mesh.polygons:
        loops=list(face.loop_indices)
        for i,j in zip(loops,loops[1:]+loops[:1]):
            v=mesh.vertices[mesh.loops[i].vertex_index].co
            w=mesh.vertices[mesh.loops[j].vertex_index].co
            if abs((v-w).length-(layer.data[i].uv-layer.data[j].uv).length)>1e-5:
                raise ValueError("Nonmetric roof edge UV "+o.name)
            roof_edges+=1
report["native_roof_uv_edges"]=roof_edges
report["native_service_samples"]=sum(len(l.get("service_samples",[])) for l in levels)
report["native_window_grid_samples"]=sum(len(l.get("window_grid_samples",[])) for l in levels)
report["native_door_frame_samples"]=sum(len(l.get("door_frame_samples",[])) for l in levels)
report["native_rail_web_samples"]=sum(len(l.get("rail_web_samples",[])) for l in levels)
report["native_profile_uv_loops"]=sum(o.get("bim_profile_uv_count",0) for o in scene.objects if o.type=="MESH")
report["native_wall_face_samples"]=sum(len(l.get("wall_face_samples",[])) for l in levels)
report["native_partition_glass_samples"]=sum(len(l.get("partition_glass_samples",[])) for l in levels)
report["native_screen_samples"]=sum(len(l.get("screen_samples",[])) for l in levels)
report["native_fitout_samples"]=sum(len(l.get("fitout_samples",[])) for l in levels)
report["native_network_air_rays"]=sum(len(l.get("network_air_rays",[])) for l in levels)
report["native_network_terminal_samples"]=sum(len(l.get("network_surface_samples",[])) for l in levels)
report["native_roof_seam_samples"]=sum(len(l.get("roof_seam_samples",[])) for l in levels)
report["native_corner_curtain_samples"]=sum(len(l.get("corner_curtain_samples",[])) for l in levels)
report["native_roof_detail_samples"]=sum(len(l.get("roof_detail_samples",[])) for l in levels)
(out/"validation.json").write_text(json.dumps(report,indent=2))
# Architectural review cameras. Actual scene, not a proxy model.
scene.render.engine="CYCLES"
scene.cycles.device="CPU"
scene.cycles.samples=16
scene.cycles.use_denoising=True
scene.render.resolution_x=960;scene.render.resolution_y=640;scene.render.resolution_percentage=100
if "--corner-only" in sys.argv or "--glazed-roof-only" in sys.argv:
    scene.cycles.samples=8
    scene.render.resolution_x=640;scene.render.resolution_y=426
scene.render.image_settings.file_format="JPEG";scene.render.image_settings.quality=88
scene.world=bpy.data.worlds.new("Daylight")
scene.world.use_nodes=True
bg=scene.world.node_tree.nodes.get("Background")
bg.inputs["Color"].default_value=(.55,.67,.85,1);bg.inputs["Strength"].default_value=.85
bpy.ops.object.light_add(type="SUN",location=(3,-4,10))
sun=bpy.context.object;sun.rotation_euler=(.38,-.5,-.4);sun.data.energy=2.0;sun.data.angle=.12
# Ground plane outside enclosure.
bpy.ops.mesh.primitive_plane_add(size=200,location=(10,8,-.31))
ground=bpy.context.object;ground.name="Review ground"
mat=bpy.data.materials.new("Review site");mat.diffuse_color=(.21,.26,.20,1);mat.use_nodes=True
mat.node_tree.nodes.get("Principled BSDF").inputs["Base Color"].default_value=mat.diffuse_color
ground.data.materials.append(mat)
def render(name,eye,target,lens):
    bpy.ops.object.camera_add(location=eye)
    cam=bpy.context.object;cam.rotation_euler=(Vector(target)-cam.location).to_track_quat("-Z","Y").to_euler()
    cam.name="Review | "+name.title()
    cam.data.lens=lens;scene.camera=cam
    scene.render.filepath=str(out/(name+".jpg"))
    bpy.ops.render.render(write_still=True)
for l in levels:
    for view in l.get("glazed_roof_reviews",[]):
        label=view["name"].lower().replace(" ","-")
        render("roof-glazed-"+label,view["eye"],view["target"],32)
        render("roof-interior-"+label,view["interior_eye"],view["interior_target"],18)
if "--glazed-roof-only" in sys.argv:
    bpy.ops.wm.save_as_mainfile(filepath=str(out/"building-review.blend"),compress=True)
    sys.exit(0)
for l in levels:
    for view in l.get("corner_curtain_reviews",[]):
        render("facade-corner-"+view["name"].lower().replace(" ","-")+"-"+str(l["elevation"]),view["eye"],view["target"],view["lens"])
if "--corner-only" in sys.argv:
    bpy.ops.wm.save_as_mainfile(filepath=str(out/"building-review.blend"),compress=True)
    sys.exit(0)
render("exterior",(34,-25,19),(10,8,3),43)
render("courtyard",(8,8,1.65),(17,13,3.5),20)
render("interior",(13.5,3.65,1.65),(3.5,2.1,2),22)
stairs=[s for l in levels for s in l.get("stairs",[])]
if stairs:
    s=stairs[0];frame=StairFrame(tuple(s["origin"]),s.get("heading_deg",0))
    base=s["from"]+s.get("base_offset",0.)
    render("stair",(*frame.xy(-1.05,s["width"]*.5),base+1.55),
           (*frame.xy(s["run"]*.8,s["width"]*.5),base+s["rise"]*.85+1.1),20)
    if s.get("layout")=="switchback":
        upper=stairs[1];frame=StairFrame(tuple(upper["origin"]),upper["heading_deg"])
        top=upper["from"]+upper["base_offset"]+upper["rise"]
        render("switchback",(*frame.xy(upper["run"]+1.,upper["width"]*.5),top+1.55),
               (*frame.xy(upper["run"]*.2,upper["width"]*.5),top-.85),22)
else:
    render("stair",(0.85,2.45,1.55),(6.6,2.45,3.5),20)
render("terrace",(19,8,5.20),(8,9,4.7),24)
for l in levels:
    for view in l.get("solar_shade_reviews",[]):
        render("facade-"+view["name"].lower().replace(" ","-")+"-"+str(l["elevation"]),view["eye"],view["target"],view["lens"])
for l in levels:
    if l.get("exterior_assembly_result"):
        zz=l["elevation"]
        render("facade-corner-"+str(zz),(22,-3,zz+1.75),(19.85,.15,zz+1.6),38)
        render("facade-reveal-"+str(zz),(6,-2.6,zz+1.65),(6,0,zz+1.5),42)
for l in levels:
    for view in l.get("profile_trim_reviews",[]):
        render("profile-"+view["kind"]+"-"+str(l["elevation"]),view["eye"],view["target"],view["lens"])
for l in levels:
    if l.get("window_grid_review"):
        view=l["window_grid_review"]
        render("window-grid-"+str(l["elevation"]),view["eye"],view["target"],view["lens"])
    if l.get("door_detail_review"):
        view=l["door_detail_review"]
        render("door-seated-frame-"+str(l["elevation"]),view["eye"],view["target"],view["lens"])
    for view in l.get("operable_door_reviews",[]):
        ids=view.get("ids",[view["id"]])
        pivots=[o for o in scene.objects if o.type=="EMPTY" and o.get("bim_door_id") in ids]
        label=view.get("label","operable-door").replace(" ","-")
        fill=None
        if view.get("fill"):
            eye,target=Vector(view["eye"]),Vector(view["target"])
            light=bpy.data.lights.new("Partition review fill","AREA")
            light.energy=350;light.shape="DISK";light.size=2.0
            fill=bpy.data.objects.new("Partition review fill",light);scene.collection.objects.link(fill)
            fill.location=eye+Vector((0,0,.55))
            fill.rotation_euler=(target-fill.location).to_track_quat("-Z","Y").to_euler()
        render(label+"-open-"+str(l["elevation"]),view["eye"],view["target"],view["lens"])
        for fraction,pose in ((view.get("intermediate_fraction",.5),"intermediate"),(1.,"closed")):
            if pose=="intermediate" and not view.get("intermediate"):continue
            for pivot in pivots:
                if pivot.get("bim_motion_kind") in ("fold","path"):
                    pivot.parent["closed_fraction"]=fraction;pivot.parent.update_tag()
                elif pivot.get("bim_motion_kind")=="translate":
                    pivot.location=Vector(pivot["bim_open_position"])+Vector(pivot["close_delta_m"])*fraction
                else:pivot.rotation_euler.z=pivot["close_delta_rad"]*fraction
            bpy.context.view_layer.update()
            render(label+"-"+pose+"-"+str(l["elevation"]),view["eye"],view["target"],view["lens"])
        for pivot in pivots:
            if pivot.get("bim_motion_kind") in ("fold","path"):
                pivot.parent["closed_fraction"]=0.;pivot.parent.update_tag()
            else:
                pivot.rotation_euler.z=0.;pivot.location=Vector(pivot["bim_open_position"])
        bpy.context.view_layer.update()
        if fill:bpy.data.objects.remove(fill,do_unlink=True)
    for view in l.get("rail_reviews",[]):
        render(view["name"],view["eye"],view["target"],view["lens"])
for l in levels:
    for assembly in l.get("structural_assemblies_result",[]):
        if assembly["type"]=="canopy":
            render("entrance",(*assembly["camera_eye"],l["elevation"]+2.1),
                   (*assembly["camera_target"],l["elevation"]+1.6),25)
            break
for l in levels:
    for atrium in l.get("atrium_clearance_samples",[]):
        xy=atrium["xy"][len(atrium["xy"])//2]
        render("atrium",(xy[0]-4.0,xy[1]-.5,l["elevation"]+1.65),
               (xy[0],xy[1],l["elevation"]+4.4),23)
        break
    for assembly in l.get("structural_assemblies_result",[]):
        if assembly["type"] in ("gable_roof","compound_roof"):
            x,y=assembly["camera_target"]
            suffix="" if assembly["type"]=="gable_roof" else "-"+assembly["name"].lower().replace(" ","-")
            render("roof"+suffix,(x+12,y-17,assembly["ridge_elevation"]+8),
                   (x,y,assembly["ridge_elevation"]-.6),36)
            if assembly.get("open_interior"):
                render("roof-interior"+suffix,(x-3.5,y-.25,l["elevation"]+1.65),
                       (x+2,y,assembly["ridge_elevation"]-.45),20)
for l in levels:
    if l.get("service_assemblies_result"):
        for room in l["rooms"]:
            if not any(s["room"]==room["name"] for s in l.get("service_routes",[])):continue
            routes=[s for s in l.get("service_routes",[]) if s["room"]==room["name"]]
            x,y=routes[0]["points"][0];X,Y=routes[0]["points"][-1]
            z=l["elevation"]
            render("services-"+room["name"].lower().replace(" ","-"),(x,y-.55,z+1.60),
                   ((x+X)/2,(y+Y)/2,z+l["clear_height"]-.25),22)
for l in levels:
    for term in l.get("network_terminals",[]):
        x,y=term["xy"];z=l["elevation"]
        render("network-ceiling-terminal",(x-1.1,y-1.8,z+1.4),(x,y,term["bottom"]),24)
    if l.get("network_crossings"):
        q=l["network_crossings"][0];a=q["a"];b=q["b"];z=l["elevation"]
        render("network-wall-crossing",(a[0]+1.15,12.7,z+1.65),
               ((a[0]+b[0])/2,11,a[2]),23)
for l in levels:
    for view in l.get("suspended_ceiling_reviews",[]):
        eye,target=Vector(view["eye"]),Vector(view["target"])
        fill=None
        if not view.get("lighting"):
            light=bpy.data.lights.new("Ceiling review fill","AREA")
            light.energy=250;light.shape="DISK";light.size=1.5
            fill=bpy.data.objects.new("Ceiling review fill",light);scene.collection.objects.link(fill)
            fill.location=eye
            fill.rotation_euler=(target-eye).to_track_quat("-Z","Y").to_euler()
        render("ceiling-"+view["name"].lower().replace(" ","-"),eye,target,view["lens"])
        if fill:bpy.data.objects.remove(fill,do_unlink=True)
for l in levels:
    for q in l.get("access_floor_result",[]):
        eye,target=Vector(q["camera_eye"]),Vector(q["camera_target"])
        light=bpy.data.lights.new("Access floor review fill","AREA")
        light.energy=350;light.shape="DISK";light.size=1.5
        fill=bpy.data.objects.new("Access floor review fill",light);scene.collection.objects.link(fill)
        fill.location=eye
        fill.rotation_euler=(target-eye).to_track_quat("-Z","Y").to_euler()
        render("access-floor-"+q["name"].lower().replace(" ","-"),eye,target,22)
        bpy.data.objects.remove(fill,do_unlink=True)
    for fitout in l.get("fitout_result",[]):
        render("fitout-"+fitout["name"].lower().replace(" / ","-").replace(" ","-"),fitout["camera_eye"],fitout["camera_target"],20)
for l in levels:
    for i,screen in enumerate(l.get("privacy_screens",[])):
        pts=screen["points"];x=sum(p[0] for p in pts)/len(pts);y=sum(p[1] for p in pts)/len(pts);z=l["elevation"]
        render("privacy-screen-"+str(i+1),(x+.20,y+2.10,z+1.80),(x,y,z+.95),22)
print("Native clearance samples",len(checks),"UV samples",uv_checks,flush=True)

# Preserve the clean game-environment scene; also provide a ready-to-render
# review copy with the actual cameras, daylight and site.
scene.camera=bpy.data.objects["Review | Exterior"]
scene.render.filepath="//exterior.jpg"
bpy.ops.wm.save_as_mainfile(filepath=str(out/"building-review.blend"),compress=True)

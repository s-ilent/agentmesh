"""Build a shared-boundary architectural foundation from a metric cell recipe."""
import argparse, json, subprocess, sys, uuid
from pathlib import Path
import numpy as np
import shapely as sh
from shapely.geometry import Polygon, LineString
from shapely.ops import polygonize
import trimesh as tm
import ifcopenshell
import ifcopenshell.geom
from ifcopenshell.api import project, root, unit, context, aggregate, spatial, geometry, feature, material

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]))
from agentmesh.architectural_finish import resolve_profiles
def union(items):
    return sh.union_all(list(items),grid_size=1e-7)
def pieces(p):
    for x in sh.get_parts(p):
        if x.geom_type=="Polygon" and x.area>1e-8:
            yield sh.orient_polygons(x)
def prism(p,z0,z1):
    v=[];ix={};faces=[]
    def vertex(x,y,z):
        key=(round(x,9),round(y,9),round(z,9))
        if key not in ix:ix[key]=len(v);v.append(key)
        return ix[key]
    for t in sh.constrained_delaunay_triangles(p).geoms:
        xy=list(sh.orient_polygons(t).exterior.coords)[:3]
        faces.extend([[vertex(x,y,z1) for x,y in xy],
                      [vertex(x,y,z0) for x,y in xy[::-1]]])
    for ring in [p.exterior,*p.interiors]:
        for a,b in zip(ring.coords,list(ring.coords)[1:]):
            u,w=vertex(*a,z0),vertex(*b,z0);q,r=vertex(*a,z1),vertex(*b,z1)
            faces.extend([[u,w,r],[u,r,q]])
    mesh=tm.Trimesh(vertices=v,faces=faces,process=False)
    if not mesh.is_watertight or not mesh.is_winding_consistent or mesh.volume<=0:
        raise ValueError("invalid IFC solid")
    return mesh

class Building:
    def __init__(self,name,z):
        self.file=project.create_file(version="IFC4")
        f=self.file
        pr=root.create_entity(f,ifc_class="IfcProject",name=name)
        metre=unit.add_si_unit(f,unit_type="LENGTHUNIT")
        unit.assign_unit(f,units=[metre])
        model=context.add_context(f,context_type="Model")
        self.body=context.add_context(f,context_type="Model",context_identifier="Body",
                                      target_view="MODEL_VIEW",parent=model)
        site=root.create_entity(f,ifc_class="IfcSite",name="Site")
        b=root.create_entity(f,ifc_class="IfcBuilding",name=name)
        aggregate.assign_object(f,products=[site],relating_object=pr)
        aggregate.assign_object(f,products=[b],relating_object=site)
        self.storeys={}
        for z in ([z] if isinstance(z,(int,float)) else z):
            s=root.create_entity(f,ifc_class="IfcBuildingStorey",name=f"Level {z:g}")
            s.Elevation=z
            aggregate.assign_object(f,products=[s],relating_object=b)
            self.storeys[z]=s
        self.products={}
        self.name=name
        self.identities={}
        self.space_ids={}
        self.materials={}
    def add(self,name,cls,g,z0,z1,level,kind,mat=None, container=True, meshes=None):
        if meshes is None:meshes=[prism(p,z0,z1) for p in pieces(g)]
        if not meshes:return None
        f=self.file
        obj=root.create_entity(f,ifc_class=cls,name=name)
        key=f"{level:g}/{cls}/{name}"
        self.identities[key]=self.identities.get(key,0)+1
        obj.GlobalId=ifcopenshell.guid.compress(uuid.uuid5(uuid.NAMESPACE_URL,"agentmesh/bim/"+self.name+"/"+key+"/"+str(self.identities[key])).hex)
        joined=tm.util.concatenate(meshes)
        rep=geometry.add_mesh_representation(f,self.body,
                vertices=[joined.vertices.tolist()],
                faces=[joined.faces.tolist()],unit_scale=1.)
        geometry.assign_representation(f,obj,rep)
        geometry.edit_object_placement(f,obj,is_si=True)
        if cls=="IfcSpace":
            aggregate.assign_object(f,products=[obj],relating_object=self.storeys[level])
            self.space_ids[name]=obj.GlobalId
        elif container:
            spatial.assign_container(f,products=[obj],relating_structure=self.storeys[level])
        if mat:
            if mat not in self.materials:self.materials[mat]=material.add_material(f,name=mat)
            material.assign_material(f,products=[obj],type="IfcMaterial",material=self.materials[mat])
        self.products[obj.GlobalId]={"name":name,"ifc_class":cls,"kind":kind,"level":level,
                                      "material":mat,"volume":sum(m.volume for m in meshes),
                                      "bounds":[np.min([m.bounds[0] for m in meshes],axis=0).tolist(),
                                                np.max([m.bounds[1] for m in meshes],axis=0).tolist()]}
        return obj
    def hole(self,wall,name,g,z0,z1,level):
        o=self.add(name,"IfcOpeningElement",g,z0,z1,level,"opening",container=False)
        if o:feature.add_feature(self.file,feature=o,element=wall)
        return o

def cross_section(mesh,height):
    """Actual OpenCascade triangulation sliced at a non-vertex elevation.

    Polygonize closed contour edges and classify nested rings by parity.
    This checks the full portal footprint, not just a few centreline rays.
    """
    seg=tm.intersections.mesh_plane(mesh,[0,0,1],[0,0,height])[:,:,:2]
    if not len(seg):return Polygon()
    seg=np.round(seg,7)
    polygons=polygonize(sh.union_all([LineString(s) for s in seg]))
    result=[]
    for p in polygons:
        q=p.representative_point();x,y=q.x,q.y
        n=sum((ay>y)!=(by>y) and x<ax+(y-ay)*(bx-ax)/(by-ay)
              for (ax,ay),(bx,by) in seg)
        if n%2:result.append(p)
    return union(result)

def checked(label, geom):
    if geom.area > 1e-5:
        pt = geom.representative_point()
        raise ValueError(f"{label}: {geom.area:.6f} m² near ({pt.x:.4f}, {pt.y:.4f})")

def build(recipe, out, homemaker, *, building=None, floor_void=None, ceiling_void=None, roof_omit=None, decorate=None):
    out.mkdir(parents=True,exist_ok=True)
    if any(out.iterdir()):
        raise ValueError("Output directory must be empty; choose a fresh build location")
    z=float(recipe.get("elevation",0))
    h=float(recipe["clear_height"])
    t=float(recipe["wall_thickness"])
    lining=float(recipe["wall_finish"])
    ff=float(recipe["floor_finish"])
    slab=float(recipe["slab_depth"])
    cf=float(recipe["ceiling_finish"])
    roof=float(recipe["roof_depth"])
    if not np.isfinite([z,h,t,lining,ff,slab,cf,roof]).all() or min(h,t,lining,ff,cf)<=0 or 2*lining>=t or slab<=ff or roof<=cf:
        raise ValueError("Invalid layer dimensions")
    cells={}
    indoor={}
    for r in recipe["rooms"]:
        key=r["name"]
        raw=Polygon(r["vertices"])
        if not raw.is_valid or not np.isfinite(r["vertices"]).all():
            raise ValueError(f"Invalid cell {key}")
        p=sh.set_precision(raw,1e-7)
        if key in cells or not p.is_valid or p.is_empty or p.area<=.01 or p.interiors:
            raise ValueError(f"Invalid or duplicate cell {key}")
        checked(f"{key} overlaps another cell",p.intersection(union(cells.values())))
        cells[key]=p
        if not r.get("outdoor",False): indoor[key]=p
    if not indoor: raise ValueError("At least one indoor cell required")
    doc={"format":"homemaker-rooms","name":recipe["name"],"rooms":[
        dict(name=k,vertices=list(p.exterior.coords)[:-1],elevation=z,height=h,
             usage="living" if k in indoor else "outside") for k,p in cells.items()]}
    (out/"rooms.json").write_text(json.dumps(doc,indent=2))
    subprocess.run([sys.executable,str(HERE/"topology.py"),str(out/"rooms.json"),str(out/"topology.json"),str(homemaker)],check=True)
    topo=json.loads((out/"topology.json").read_text())
    # Read the resolved cells, not independently authored wall endpoints.
    cells={r["name"]:Polygon(r["vertices"]) for r in topo["cells"]}
    indoor={k:cells[k] for k in indoor}
    wall=union(p.boundary.buffer(t/2,cap_style="flat",join_style="mitre") for p in indoor.values())
    # Keep one continuous core ring, and separate non-overlapping finish layers.
    roomfaces=union(p.boundary.buffer(t/2-lining,cap_style="flat",join_style="mitre") for p in indoor.values())
    core=wall.intersection(roomfaces)
    from wall_geometry import prepare as prepare_walls
    from agentmesh.wall_plan import aperture_thickness
    wall,base_core,custom_walls,wall_report=prepare_walls(recipe,indoor,wall,core)
    custom_footprint=union(q["outer"] for q in custom_walls)
    core=union([base_core,*(q["core"] for q in custom_walls)]) if custom_walls else core
    skin=wall.difference(core)
    base_skin=sh.difference(skin,custom_footprint,grid_size=1e-7) if custom_walls else skin
    from agentmesh.exterior_wall import settings as exterior_settings,layers as exterior_layers
    exterior_config=exterior_settings(recipe.get("exterior_assembly"),t)
    exterior_rows=[]
    if exterior_config:
        base_core,base_skin,exterior_rows=exterior_layers(union(indoor.values()),wall,base_core,base_skin,t,exterior_config)
        core=union([base_core,*(q["core"] for q in custom_walls)])
    allfloor=union([*cells.values(),wall])
    allroof=union([*indoor.values(),wall])
    cuts=[]
    names=set()
    traversable=[]
    for a in recipe.get("apertures",[]):
        key=a["name"]; owners=a["rooms"]
        if key in names: raise ValueError(f"Duplicate aperture {key}")
        names.add(key)
        if len(owners)!=2 or owners[0] not in indoor or owners[1]==owners[0] or (owners[1]!="exterior" and owners[1] not in cells):
            raise ValueError(f"{key}: aperture requires indoor room and adjacent cell or exterior")
        edge=LineString(a["segment"]);lo=float(a.get("sill",0));hi=float(a["head"])
        if len(edge.coords)!=2 or edge.length<=.01 or not 0<=lo<hi<h:
            raise ValueError(f"{key}: invalid aperture segment or height")
        boundary=cells[owners[0]].boundary
        if owners[1]=="exterior":
            boundary=boundary.intersection(union(cells.values()).boundary)
        else:
            boundary=boundary.intersection(cells[owners[1]].boundary)
            if not any(set(f["rooms"])==set(owners) for f in topo["shared_faces"]):
                raise ValueError(f"{key}: not a resolved shared face")
        if edge.difference(boundary.buffer(1e-6)).length>1e-6:
            raise ValueError(f"{key}: segment must lie on declared boundary")
        # The authored span is the finished clear opening. In decorated
        # builds reserve the full door frame in the rough opening itself.
        rough=edge;cut_head=hi
        if decorate and a.get("assembly")=="door":
            from agentmesh.architectural_detail import door_rough_opening
            from multilevel import facade_dimensions
            frame_width=facade_dimensions(recipe)["frame_width"]
            segment,cut_head=door_rough_opening(a["segment"],hi,frame_width)
            rough=LineString(segment)
            if cut_head>=h or rough.difference(boundary.buffer(1e-6)).length>1e-6:
                raise ValueError(key+": door frame does not fit rough opening")
            a["rough_segment"]=segment;a["rough_head"]=cut_head
        cutter=rough.buffer(t*1.2,cap_style="flat")
        # Reject slivers at corners/other walls rather than inadvertently cut them.
        width=aperture_thickness(recipe,owners)
        a["wall_thickness"]=width
        expected=rough.length*width
        if abs(cutter.intersection(wall).area-expected)>1e-5:
            raise ValueError(f"{key}: aperture crosses a wall joint or corner")
        if any(g.intersects(cutter) and max(lo,l)<min(cut_head,u) for _,g,l,u in cuts):
            raise ValueError(f"{key}: overlapping apertures")
        cuts.append((key,cutter,lo,cut_head))
        if lo==0: traversable.append(dict(name=key,rooms=owners,width_m=edge.length,head_m=hi))
    if recipe.get("corner_curtain_walls"):
        if not decorate:raise ValueError("Corner curtain walls require the multi-level BIM receiver")
        from corner_curtains import prepare as prepare_corner_curtains
        cuts.extend(prepare_corner_curtains(recipe,indoor,wall,cuts,h))
    if recipe.get("network_sections"):
        from network_geometry import wall_cuts
        cuts.extend(wall_cuts(recipe,indoor,wall,cuts,z,h))
    if decorate and recipe.get("door_mechanisms"):
        from pocket_doors import prepare as prepare_pockets
        from multilevel import facade_dimensions
        cuts.extend(prepare_pockets(recipe,indoor,wall,cuts,custom_walls,facade_dimensions(recipe)["frame_width"]))
    B=building or Building(recipe["name"],z)
    prior=set(B.products)
    floor_void=Polygon() if floor_void is None else floor_void
    ceiling_void=Polygon() if ceiling_void is None else ceiling_void
    roof_omit=Polygon() if roof_omit is None else roof_omit
    floor_support=allfloor.difference(floor_void)
    # Resolve pitched roof deck cuts only after Homemaker room readback.
    # The same hole clips the structural deck, ceiling finish and coffer grid.
    if recipe.get("pitched_roofs") or recipe.get("compound_roofs"):
        from roof_geometry import deck_openings
        opening_specs=deck_openings(recipe,indoor,allroof.difference(roof_omit),ceiling_void)
        recipe["roof_deck_openings"]=opening_specs
        ceiling_void=union([ceiling_void,*(Polygon(v["vertices"]) for v in opening_specs)])
        recipe["ceiling_voids"]=[list(p.exterior.coords) for p in pieces(ceiling_void)]
    roof_support=allroof.difference(roof_omit).difference(ceiling_void)
    for k,p in cells.items():
        voids=[v for v in recipe.get("atrium_floor_voids",[]) if v["room"]==k]
        clear_space=p.difference(union(Polygon(v["vertices"]) for v in voids))
        B.add(k,"IfcSpace",clear_space,z,z+h,z,"space")
        for v in voids:
            B.add(v["name"]+" upper air volume","IfcSpace",Polygon(v["vertices"]),z,z+h,z,"space")
    for v in recipe.get("atrium_space_extensions",[]):
        B.add(v["name"]+" interstorey air volume","IfcSpace",Polygon(v["vertices"]),
              v["bottom"],v["top"],z,"space")
    # Finish layer cannot fill wall, except at floor-level openings.
    floor=allfloor.difference(wall).union(union(g.intersection(wall) for _,g,l,u in cuts if l==0))
    floor=floor.difference(floor_void)
    from access_floors import prepare as prepare_access_floors, receive as receive_access_floors
    access=prepare_access_floors(recipe,indoor,floor,ff,slab)
    access_zone=union(q[1] for q in access)
    B.add("Foundation","IfcSlab",floor_support.difference(access_zone),z-slab,z-ff,z,"structure","Concrete")
    for name,g,depth,*_ in access:
        B.add("Foundation recessed "+name,"IfcSlab",g,z-slab,z-ff-depth,z,"structure","Concrete")
    receive_access_floors(B,recipe,access,z,ff)
    inset=Polygon()
    for r in recipe.get("floor_insets",[]):
        patch=Polygon(r).intersection(floor)
        inset=union([inset,patch])
    checked("access floor crosses inset",access_zone.intersection(inset))
    field=floor.difference(union([inset,access_zone]))
    from room_suites import prepare as prepare_suites
    for name,patch in prepare_suites(recipe,indoor):
        if patch.difference(field).area>1e-7:
            raise ValueError(name+": wet tile finish crosses existing inset or unsupported floor")
        B.add("Floor finish wet tile "+name,"IfcCovering",patch,z-ff,z,z,"finish","WetTile")
        field=sh.difference(field,patch,grid_size=1e-7)
    if recipe.get("outdoor_paving",False):
        paving=sh.intersection(field,union(cells[k] for k in cells if k not in indoor),grid_size=1e-7)
        B.add("Floor finish paving","IfcCovering",paving,z-ff,z,z,"finish","Paving")
        field=sh.difference(field,paving,grid_size=1e-7)
    B.add("Floor finish","IfcCovering",field,z-ff,z,z,"finish","Floor")
    B.add("Floor finish inset","IfcCovering",inset,z-ff,z,z,"finish","Inset")
    B.add("Ceiling slab","IfcSlab",roof_support,z+h+cf,z+h+roof,z,"structure","Concrete")
    B.add("Ceiling finish","IfcCovering",allroof.difference(core).difference(ceiling_void),z+h,z+h+cf,z,"finish","Ceiling")
    expected={}
    wall_layers=[("Wall core",base_core,"IfcWall","structure","Concrete",h+cf)]
    skin=base_skin
    for row in custom_walls:
        label=row["name"]
        stud=row["construction"]=="stud"
        wall_layers.extend([
            ("Wall core partition "+label,row["infill"],"IfcWall","partition","PartitionInfill" if stud else "PartitionMasonry",h+cf),
            ("Wall core studs "+label,row["studs"],"IfcMember","partition","PartitionStud",h+cf),
            ("Wall finish board "+label,row["skin"],"IfcCovering","finish","PartitionBoard",h)])
    if exterior_rows:
        for label,role,field in exterior_rows:
            wall_layers.append(("Wall finish exterior "+label,field,"IfcCovering","finish",role,h))
        recipe["exterior_assembly_result"]=[dict(layer=label,role=role,area_m2=field.area,
            thickness_m=exterior_config[label]) for label,role,field in exterior_rows]
    elif recipe.get("exterior_cladding",False):
        # Separate the outside covering at the actual resolved indoor
        # footprint. Courtyard faces are exterior, shared indoor walls are not.
        exterior=sh.difference(skin,union(indoor.values()),grid_size=1e-7)
        skin=sh.difference(skin,exterior,grid_size=1e-7)
        wall_layers.append(("Wall finish exterior",exterior,"IfcCovering","finish","Cladding",h))
    wall_layers.append(("Wall finish",skin,"IfcCovering","finish","Wall",h))
    if custom_walls:
        # Near the uninterrupted head band, sample the physical board
        # faces of each section from both rooms. Avoid junction returns
        # and cutouts using the actual layer polygons.
        from shapely.geometry import Point
        import math
        recipe["wall_face_samples"]=[]
        for row,schedule in zip(custom_walls,wall_report):
            width=row["thickness"];z_probe=h-.23
            blocked=union(g for _,g,lo,hi in cuts if lo<z_probe<hi)
            for a,b in schedule["segments"]:
                length=math.dist(a,b);u=(b[0]-a[0])/length;v=(b[1]-a[1])/length
                if length<.6:continue
                for fraction in (.25,.5,.75):
                    x=a[0]+(b[0]-a[0])*fraction;y=a[1]+(b[1]-a[1])*fraction
                    probes=[]
                    for sign in (-1,1):
                        nx,ny=-v*sign,u*sign
                        face=Point(x+nx*width/2,y+ny*width/2)
                        inside=Point(face.x-nx*.003,face.y-ny*.003)
                        outside=Point(face.x+nx*.035,face.y+ny*.035)
                        if not row["skin"].covers(inside) or wall.covers(outside) or blocked.buffer(.005).covers(inside):
                            break
                        probes.append(dict(name=row["name"],origin=[outside.x,outside.y,z+z_probe],
                                           direction=[-nx,-ny,0],distance=.055,
                                           target=[face.x,face.y,z+z_probe],expected="PartitionBoard"))
                    if len(probes)==2:
                        recipe["wall_face_samples"].extend(probes);break
    for label,g,cls,kind,mat,top in wall_layers:
        for n,p in enumerate(pieces(g)):
            obj=B.add(f"{label} {n}",cls,p,z-ff,z+top,z,kind,mat)
            volume=p.area*(top+ff)
            for name,cutter,lo,hi in cuts:
                bottom=-ff if lo==0 else lo
                overlap=p.intersection(cutter)
                if overlap.area<=1e-8: continue
                B.hole(obj,name,cutter,z+bottom,z+hi,z)
                volume-=overlap.area*(hi-bottom)
            expected[obj.GlobalId]=volume
    if decorate:decorate(B,recipe,cells,indoor,wall,cuts,z,h,floor=floor,roof_support=roof_support)
    path=out/"building.ifc";B.file.write(str(path))
    f=ifcopenshell.open(str(path));settings=ifcopenshell.geom.settings();settings.set("use-world-coords",True)
    records=[]
    for guid,info in B.products.items():
        if guid in prior or info["kind"] in ("space","opening"):continue
        # Keep shape owner alive while converting its C++ data (below).
        shape=ifcopenshell.geom.create_shape(settings,f.by_guid(guid))
        m=tm.Trimesh(np.asarray(shape.geometry.verts).reshape(-1,3),np.asarray(shape.geometry.faces).reshape(-1,3),process=True)
        target=expected.get(guid,info["volume"])
        if not m.is_watertight or not m.is_winding_consistent or abs(m.volume-target)>max(.001,target*1e-5):
            raise ValueError(f"{info['name']}: invalid IFC solid, actual {m.volume:g}, expected {target:g}")
        if info.get("profile_uv") or info.get("grid_section") or info["kind"]=="door_leaf_frame":
            # A volume test alone does not prove corner fusion. Check
            # connected face adjacency and reject coincident triangles.
            from agentmesh.curves import connected_triangle_shell
            if not connected_triangle_shell(m.faces):
                raise ValueError(info["name"]+": disconnected or duplicated profile faces")
            info["connected_profile_verified"]=True
        if info.get("grid_section"):
            from profile_trim import audit_grid_section
            info["grid_section_checks"]=audit_grid_section(m,info["grid_section"])
        records.append(dict(info,guid=guid,vertices=m.vertices.tolist(),faces=m.faces.tolist()))
    # Persist evaluated geometry before section validation for failure diagnosis.
    (out/"meshes.json").write_text(json.dumps(records))
    def evaluated_section(row,height):
        mesh=tm.Trimesh(row["vertices"],row["faces"],process=False)
        if exterior_rows and row["name"].startswith(("Wall core","Wall finish")):
            from agentmesh.profiles import indexed_mesh_section
            section=indexed_mesh_section(mesh,height)
            if section is not None:return section
        return cross_section(mesh,height)
    def section(prefix,height):
        return union(evaluated_section(r,height) for r in records if r["name"].startswith(prefix))
    foundation_sample=z-(slab+ff)/2 if not access else z-slab+.05
    checked("foundation coverage",floor_support.symmetric_difference(section("Foundation",foundation_sample)))
    finish_sample=z-ff/2 if not access else z-min(ff/2,.004)
    access_finish=union(section(q[0],finish_sample) for q in access)
    checked("floor coverage",floor.symmetric_difference(union([section("Floor finish",finish_sample),access_finish])))
    for name,g,depth,*_ in access:
        checked("recessed slab bearing",g.symmetric_difference(section("Foundation recessed "+name,z-ff-depth-.01)))
        checked("access floor top backing",g.intersection(section("Foundation",z-ff-depth+.01)))
    checked("roof coverage",roof_support.symmetric_difference(section("Ceiling slab",z+h+(cf+roof)/2)))
    checked("ceiling join",core.difference(section("Wall core",z+h+cf/2)))
    checked("wall base support",wall.difference(floor_void).difference(section("Foundation",z-(slab+ff)/2)))
    heights=sorted({0.,h,*[v for _,_,l,u in cuts for v in (l,u)]})
    layer_checks=0
    for a,b in zip(heights,heights[1:]):
        mid=(a+b)/2
        actualcore=section("Wall core",z+mid);actualskin=section("Wall finish",z+mid)
        checked("wall layer overlap",actualcore.intersection(actualskin))
        target=wall.difference(union(g for _,g,l,u in cuts if l<mid<u))
        checked(f"wall/portal coverage at {mid:g}m",target.symmetric_difference(union([actualcore,actualskin])))
        if custom_walls or exterior_rows:
            active_cuts=union(g for _,g,l,u in cuts if l<mid<u)
            for label,g,cls,kind,mat,top in wall_layers:
                actual=union(evaluated_section(r,z+mid)
                    for r in records if r["name"].rsplit(" ",1)[0]==label)
                expected_layer=g.difference(active_cuts)
                checked(label+" material coverage",expected_layer.symmetric_difference(actual))
                layer_checks+=1
    (out/"meshes.json").write_text(json.dumps(records))
    if building is None:
        (out/"material_profiles.json").write_text(json.dumps(resolve_profiles(recipe.get("material_profiles",{})),indent=2))
    report={"cells":len(cells),"shared_faces":len(topo["shared_faces"]),"apertures":len(cuts),"ifc_voids":len(f.by_type("IfcRelVoidsElement")),"solids":len(records),"section_checks":len(heights)-1,"status":"passed"}
    folding={q["name"]:q for q in recipe.get("hardware_result",[]) if q.get("mechanism") in ("folding","movable")}
    for connection in traversable:
        if connection["name"] in folding:
            q=folding[connection["name"]]
            connection["nominal_width_m"]=connection["width_m"]
            connection["nominal_head_m"]=connection["head_m"]
            connection["width_m"]=q["clear_open_width_m"]
            connection["head_m"]=q["clear_open_head_m"]
    report["walkable_connections"]=traversable
    report["wall_sections"]=wall_report
    report["wall_layer_checks"]=layer_checks
    report["grid_section_checks"]=sum(r.get("grid_section_checks",0) for r in records)
    (out/"validation.json").write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2))
    return records,report,topo

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("recipe",type=Path);p.add_argument("output",type=Path)
    p.add_argument("--homemaker",required=True,type=Path,help="Pinned external source checkout")
    p.add_argument("--blender",help="Optional Blender executable: save native mesh collections and verify reopened file")
    args=p.parse_args()
    recipe=json.loads(args.recipe.read_text())
    if "levels" in recipe:
        from multilevel import build_multilevel
        build_multilevel(recipe,args.output.resolve(),args.homemaker.resolve())
    else:build(recipe,args.output.resolve(),args.homemaker.resolve())
    if args.blender:subprocess.run([args.blender,"-b","--factory-startup","--python-exit-code","1","--python",str(HERE/"save_blender.py"),"--",str(args.output.resolve())],check=True)
if __name__=="__main__":main()

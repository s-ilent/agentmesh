"""Compile room subdivisions before topology resolution; build low screens."""
import math
import shapely as sh
from shapely.geometry import Polygon,Point,box,mapping
from agentmesh.partition_plan import split_room,screen_layout
from build import union,pieces

def subdivide(level):
    rooms={r["name"]:dict(r) for r in level["rooms"]}
    if len(rooms)!=len(level["rooms"]):raise ValueError("Duplicate room")
    results=[]
    for spec in level.get("room_subdivisions",[]):
        if set(spec)-{"parent","children","segment","seed"}:raise ValueError("Unknown subdivision option")
        parent=spec["parent"];children=spec["children"]
        if parent not in rooms or rooms[parent].get("outdoor") or len(children)!=2:
            raise ValueError("Subdivision requires an indoor parent and two children")
        names=[c["name"] for c in children]
        if len(set(names))!=2 or any(not n or (n in rooms and n!=parent) for n in names):
            raise ValueError("Duplicate subdivision child name")
        source=rooms.pop(parent)
        a,b=split_room(Polygon(source["vertices"]),spec["segment"],spec["seed"])
        for child,p in zip(children,(a,b)):
            if set(child)-{"name","exterior_glazing"} or not isinstance(child.get("exterior_glazing",True),bool):
                raise ValueError("Unknown child room option")
            row=dict(source,**child);row["vertices"]=list(p.exterior.coords)[:-1]
            rooms[row["name"]]=row
        results.append(dict(parent=parent,children=names,area_m2=[a.area,b.area],
                            segment=spec["segment"]))
    level["rooms"]=list(rooms.values())
    if results:level["subdivision_result"]=results

def interfaces(level,rooms,indoors):
    rules={}
    for spec in level.get("partition_interfaces",[]):
        if set(spec)-{"rooms","mode","door_width","door_head","door_leaf","position"}:
            raise ValueError("Unknown partition interface option")
        owners=spec["rooms"];key=frozenset(owners);mode=spec.get("mode","glazed")
        if len(owners)!=2 or len(key)!=2 or not key<=set(indoors) or key in rules:
            raise ValueError("Invalid or duplicate partition interface")
        if rooms[owners[0]].boundary.intersection(rooms[owners[1]].boundary).length<.1:
            raise ValueError("Partition interface must join adjacent indoor cells")
        if mode not in ("solid","door","glazed") or spec.get("door_leaf","glass") not in ("glass","solid"):
            raise ValueError("Invalid partition mode or leaf")
        width=spec.get("door_width",1.0);head=spec.get("door_head",2.25);pos=spec.get("position",.5)
        if not all(math.isfinite(v) for v in (width,head,pos)) or not (
            .80<=width<=1.8 and 2.05<=head<level["clear_height"]-.10 and .1<=pos<=.9):
            raise ValueError("Invalid partition door dimensions")
        rules[key]=dict(mode=mode,width=width,head=head,position=pos,leaf=spec.get("door_leaf","glass"))
    return rules

def receive_screens(B,recipe,indoor,z,h,floor,cuts,guard_keepout,leaf_keepouts,overhead):
    specs=recipe.get("privacy_screens",[])
    if not specs:return Polygon()
    t=recipe["wall_thickness"];occupied=[];names=set();reports=[];samples=[]
    recipe["screen_result"]=reports;recipe["screen_samples"]=samples
    forbidden=union([guard_keepout,*leaf_keepouts,overhead,
                     *(g.buffer(.85,join_style="mitre") for _,g,lo,_ in cuts if lo==0),
                     *(Polygon(p) for p in recipe.get("floor_voids",[])),
                     *(Polygon(p) for p in recipe.get("ceiling_voids",[]))])
    for spec in specs:
        if set(spec)-{"name","room","points","height","thickness","pitch","post_width","glazed_above"}:
            raise ValueError("Unknown screen option")
        name=spec["name"];room=spec["room"];height=spec.get("height",1.65)
        glass=spec.get("glazed_above")
        if not name or name in names or room not in indoor or not math.isfinite(height) or not 1.10<=height<=min(2.1,h-.25):
            raise ValueError("Invalid privacy screen")
        names.add(name)
        if glass is not None and (not math.isfinite(glass) or not .50<=glass<=height-.20):
            raise ValueError(name+": invalid screen glazing height")
        outer,frame,field=screen_layout(spec["points"],spec.get("thickness",.075),
                                       spec.get("pitch",1.15),spec.get("post_width",.045))
        if not indoor[room].buffer(-t/2-.04).covers(outer) or outer.difference(floor).area>1e-7:
            raise ValueError(name+": screen outside supported clear room")
        if outer.buffer(.02).intersection(union([forbidden,*occupied])).area>1e-7:
            raise ValueError(name+": screen conflicts with circulation or other screen")
        occupied.append(outer)
        count=0
        def emit(label,g,lo,hi,role):
            nonlocal count
            for i,p in enumerate(pieces(g)):
                B.add(name+" "+label+f" {i+1}","IfcBuildingElementProxy",p,z+lo,z+hi,z,"partition",role)
                count+=1
        # Shared cross section, independent butt-jointed frame, infill and cap.
        emit("bottom rail",outer,0,.065,"ScreenFrame")
        emit("upright",frame,.065,height-.045,"ScreenFrame")
        if glass is None:emit("infill",field,.065,height-.045,"ScreenPanel")
        else:
            emit("lower infill",field,.065,glass-.025,"ScreenPanel")
            emit("mid rail",field,glass-.025,glass,"ScreenFrame")
            emit("upper infill",field,glass,height-.045,"PrivacyGlass")
        emit("top rail",outer,height-.045,height,"ScreenFrame")
        for p in pieces(field):
            q=p.representative_point()
            samples.append(dict(name=name,origin=[q.x,q.y,z+height+.08],target=z+height,
                                direction=[0,0,-1],expected="ScreenFrame"))
        reports.append(dict(name=name,room=room,components=count,footprint=mapping(outer),
                            height_m=height,glazed=glass is not None))
    return union(occupied)

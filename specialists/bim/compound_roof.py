"""Continuous hip/valley roof receiver using the AgentMesh roof-plan solver."""
import math
import shapely as sh
from shapely.geometry import Polygon, Point, box, mapping
from shapely.affinity import affine_transform
from agentmesh.roof_plan import resolve_hips, height
from agentmesh.architectural_detail import StairFrame, skylight_courses
from build import prism, pieces, union

def resolve(spec):
    if not spec["name"] or set(spec)-{"name","wings","eave_height","skin_depth","wall_width",
                                      "open_interior","room","skylights"}:
        raise ValueError("Invalid compound roof options")
    skin=spec.get("skin_depth",.10);wall=spec.get("wall_width",.16)
    if not math.isfinite(skin) or not .025<=skin<=.40 or not math.isfinite(wall) or not .06<=wall<=.50:
        raise ValueError("Invalid compound roof thickness")
    plan=resolve_hips(spec["wings"],eave_height=spec.get("eave_height",.25))
    outer=plan["footprint"]
    inner=sh.set_precision(outer.buffer(-wall,join_style="mitre"),1e-7)
    opening=sh.set_precision(outer.buffer(-(wall+.035),join_style="mitre"),1e-7)
    if inner.geom_type!="Polygon" or opening.geom_type!="Polygon" or opening.is_empty or opening.interiors:
        raise ValueError(spec["name"]+": roof wing too narrow for continuous bearing")
    return plan,outer,inner,opening,skin

def deck_openings(recipe,indoor,allroof,existing,prior):
    out=[]
    for spec in recipe.get("compound_roofs",[]):
        name=spec["name"];plan,outer,inner,opening,skin=resolve(spec)
        if not recipe.get("is_top_storey",False) or recipe.get("roof_parapet"):
            raise ValueError(name+": compound roof requires exposed top deck without parapet")
        if not allroof.buffer(1e-7).covers(outer) or any(outer.intersection(p).area>1e-7 for p in prior):
            raise ValueError(name+": unsupported or overlapping compound roof")
        prior.append(outer)
        if not spec.get("open_interior",False):continue
        owner=spec.get("room")
        if owner not in indoor or not indoor[owner].buffer(-recipe["wall_thickness"]/2-.06).covers(outer):
            raise ValueError(name+": exposed compound roof must fit one clear room")
        if opening.intersection(existing).area>1e-7:
            raise ValueError(name+": compound deck opening overlaps ceiling void")
        out.append(dict(name=name,room=owner,vertices=list(opening.exterior.coords)))
    return out

def receive(B,recipe,roof_support,z,h,contacts,generated):
    specs=recipe.get("compound_roofs",[])
    if not specs:return
    datum=z+h+recipe["roof_depth"]
    samples=recipe.setdefault("pitched_roof_samples",[])
    interior=recipe.setdefault("open_roof_samples",[])
    glazing=recipe.setdefault("roof_glazing_samples",[])
    seam_probes=recipe.setdefault("roof_seam_samples",[])
    schedules=recipe["compound_roof_plans"]=[]
    for spec in specs:
        name=spec["name"];plan,outer,inner,opening,skin=resolve(spec)
        ring=sh.difference(outer,inner,grid_size=1e-7)
        exposed=spec.get("open_interior",False)
        if not roof_support.buffer(1e-7).covers(ring if exposed else outer):
            raise ValueError(name+": compound roof outside supported deck")
        facets=plan["facets"]
        lights=[]
        for j,sk in enumerate(spec.get("skylights",[])):
            if set(sk)-{"center","length","width","heading_deg","frame_width","mullion_pitch"}:
                raise ValueError("Unknown compound roof skylight option")
            L=sk["length"]/2;W=sk["width"]/2
            frame=StairFrame(tuple(sk["center"]),sk.get("heading_deg",0))
            def world(p):return sh.set_precision(affine_transform(p,frame.affine),1e-7)
            hole=world(box(-L,-W,L,W))
            owner=[i for i,(g,_) in enumerate(facets) if g.buffer(-.10).covers(hole)]
            if len(owner)!=1 or not inner.buffer(-.10).covers(hole):
                raise ValueError(name+": skylight must lie on one roof facet away from seams and eaves")
            if exposed and not opening.buffer(-.05).covers(hole):
                raise ValueError(name+": skylight outside open roof interior")
            if any(hole.distance(p)<.08 for p,*_ in lights):
                raise ValueError(name+": skylights overlap")
            parts=[(role,world(box(*rect))) for role,rect in
                   skylight_courses((-L,-W,L,W),sk.get("frame_width",.065),sk.get("mullion_pitch",1.1))]
            lights.append((hole,owner[0],parts,j))
        def mesh_parts(g,plane,lo,hi):
            result=[]
            for p in pieces(g):
                # Exact planar facet caps using the shared prism triangulator.
                mesh=prism(p,0,1)
                mesh.vertices=[(x,y,datum+lo(height(plane,x,y))+
                                f*(hi(height(plane,x,y))-lo(height(plane,x,y))))
                               for x,y,f in mesh.vertices]
                if not mesh.is_watertight or not mesh.is_winding_consistent or mesh.volume<=0:
                    raise ValueError(name+": invalid compound roof solid")
                result.append(mesh)
            return result
        def add(label,cls,g,plane,lo,hi,mat,kind="pitched_roof"):
            if g.area<=1e-8:return None
            return B.add(name+" "+label,cls,None,0,0,z,kind,mat,meshes=mesh_parts(g,plane,lo,hi))
        zero=lambda q:0.
        under=lambda q:q
        top=lambda q:q+skin
        count=0;highest=0.
        for i,(facet,plane) in enumerate(facets):
            closure=sh.intersection(facet,ring,grid_size=1e-7)
            obj=add(f"closure {i+1}","IfcWall",closure,plane,zero,under,"GableWall")
            if obj:
                contacts.append(dict(upper=obj.GlobalId,lower=None,lower_prefix="Ceiling slab",
                                     level=z,z=datum,polygon=mapping(closure)))
                count+=1
            local_lights=[row for row in lights if row[1]==i]
            solid=sh.difference(facet,union(p for p,*_ in local_lights),grid_size=1e-7)
            add(f"hip facet {i+1}","IfcRoof",solid,plane,under,top,"PitchedRoof");count+=1
            for _,_,parts,j in local_lights:
                for k,(role,g) in enumerate(parts):
                    glass_top=lambda q:q+skin-.015
                    glass_bottom=lambda q:glass_top(q)-min(.025,skin*.5)
                    add(f"rooflight {j+1} {role} {k+1}",
                        "IfcMember" if role=="frame" else "IfcPlate",g,plane,
                        under if role=="frame" else glass_bottom,
                        top if role=="frame" else glass_top,
                        "Frame" if role=="frame" else "Glass");count+=1
                    if role=="glass":
                        p=g.representative_point();q=height(plane,p.x,p.y)
                        glazing.append(dict(name=name,origin=[p.x,p.y,datum+top(q)+.20],
                                            direction=[0,0,-1],distance=.45,expected="Glass"))
                        if exposed:
                            interior.append(dict(name=name,xy=[p.x,p.y],origin_z=z+h-.30,
                                                 target_z=datum+glass_bottom(q),expected="Glass"))
            if exposed:
                air=sh.intersection(facet,opening,grid_size=1e-7)
                add(f"hip air volume {i+1}","IfcSpace",air,plane,
                    lambda q:-recipe["roof_depth"],under,None,"space")
            for p in pieces(solid):
                safe=p.buffer(-.08)
                if safe.is_empty:continue
                probe=safe.representative_point();xy=[probe.x,probe.y];q=height(plane,*xy)
                samples.append(dict(name=name,xy=xy,top=datum+top(q)))
            if exposed:
                safe=sh.intersection(solid,opening,grid_size=1e-7).buffer(-.08)
                if not safe.is_empty:
                    p=safe.representative_point();xy=[p.x,p.y]
                    interior.append(dict(name=name,xy=xy,origin_z=z+h-.30,
                                         target_z=datum+height(plane,*xy),expected="PitchedRoof"))
            highest=max(highest,max(height(plane,*p) for p in facet.exterior.coords))
        # Ray-test the two sides of every classified seam on the evaluated
        # roof. The plan already checks exact seam height continuity.
        from shapely.geometry import LineString
        for seam in plan["seams"]:
            line=LineString([p[:2] for p in seam["vertices"]])
            p=line.interpolate(.5,normalized=True)
            a,b=line.coords[0],line.coords[-1]
            dx,dy=b[0]-a[0],b[1]-a[1];length=math.hypot(dx,dy)
            if length<.01:continue
            for sign in (-1,1):
                step=min(.008,length*.1)
                xy=[p.x-sign*dy/length*step,p.y+sign*dx/length*step]
                point=Point(*xy)
                owner=[plane for g,plane in facets if g.covers(point)]
                if len(owner)!=1 or any(g.buffer(.01).covers(point) for g,*_ in lights):continue
                seam_probes.append(dict(name=name,kind=seam["kind"],xy=xy,
                                        top=datum+height(owner[0],*xy)+skin))
        schedules.append(dict(name=name,footprint=mapping(outer),
                              facets=[dict(polygon=mapping(g),plane=plane) for g,plane in facets],
                              seams=plan["seams"],coverage_error_m2=plan["coverage_error_m2"],
                              overlap_m2=plan["overlap_m2"],max_seam_gap_m=plan["max_seam_gap_m"]))
        p=outer.representative_point()
        generated.append(dict(name=name,type="compound_roof",components=count,open_interior=exposed,
                              skylights=len(lights),ridge_elevation=datum+highest+skin,
                              camera_target=[p.x,p.y]))

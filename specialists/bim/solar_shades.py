"""Wall-backed solar shading on the resolved external envelope."""
import math
from shapely.geometry import Point,LineString
from shapely.affinity import affine_transform
from agentmesh.curtain_wall import louvre_courses
from agentmesh.curves import junction_sweep
from facade_geometry import wall_frame
from profile_trim import emit
from build import union,cross_section
import trimesh as tm


def receive(B,identity,recipe,indoor,wall,cuts,z,h,guard_keepout,leaf_keepouts):
    specs=recipe.get("solar_shades",[])
    if not specs:return
    inside=union(indoor.values());envelope=union([inside,wall])
    blocked=union([guard_keepout,*leaf_keepouts])
    t=recipe["wall_thickness"]
    windows={a["name"]:a for a in recipe["apertures"] if a["assembly"]=="glass" and a["rooms"][1] not in indoor}
    planned=[];names=set()
    def verify(name,g,lo,hi):
        if lo<z or hi>z+h or g.intersection(envelope).area>1e-7 or g.intersection(blocked).area>1e-7:
            raise ValueError(name+": shade crosses building or reserved space")
        if any(g.intersection(q).area>1e-7 and lo<H and hi>L for q,L,H in planned):
            raise ValueError(name+": overlapping solar shades")
        for height in (lo+(hi-lo)*.15,(lo+hi)/2,hi-(hi-lo)*.15):
            backing=wall.difference(union(q for _,q,L,H in cuts if z+L<height<z+H))
            if g.intersection(backing.buffer(.00005)).area<5e-7:
                raise ValueError(name+": shade has no solid wall seat")
        planned.append((g,lo,hi))
    for spec in specs:
        name=spec["name"];kind=spec["kind"]
        if name in names:raise ValueError("Duplicate solar shade")
        names.add(name)
        if kind=="louvre":
            if set(spec)-{"name","kind","aperture","projection","pitch","blade","jamb"}:
                raise ValueError(name+": unknown louvre option")
            if spec["aperture"] not in windows:raise ValueError(name+": requires exterior glazing")
            a=windows[spec["aperture"]];edge=LineString(a["segment"])
            transform=wall_frame(edge,inside,t)
            options={k:spec[k] for k in ("projection","pitch","blade","jamb") if k in spec}
            courses=louvre_courses(edge.length,z+a.get("sill",0),z+a["head"],**options)
            for i,(field,lo,hi) in enumerate(courses):
                g=affine_transform(field,transform)
                verify(name,g,lo,hi)
                # Each return must seat on its own jamb, not merely one.
                from shapely.geometry import box
                j=options.get("jamb",.08)
                for A,C in ((-j,0),(edge.length,edge.length+j)):
                    pad=affine_transform(box(A,-.00005,C,0),transform)
                    backing=wall.difference(union(q for _,q,L,H in cuts if z+L<(lo+hi)/2<z+H))
                    if backing.intersection(pad).area<pad.area*.95:
                        raise ValueError(name+": unsupported louvre jamb")
                B.add(identity(name+f" blade {i+1}"),"IfcMember",g,lo,hi,z,"facade","SolarShade")
            u,n,v,m,x,y=transform
            mid=(x+u*edge.length/2,y+v*edge.length/2)
            eye=[mid[0]+n*4-u*1.5,mid[1]+m*4-v*1.5,z+1.9]
            target=[*mid,(courses[0][1]+courses[-1][2])/2]
            count=len(courses);junctions=0
        elif kind=="ribbon":
            if set(spec)-{"name","kind","points","height","projection","thickness"}:
                raise ValueError(name+": unknown ribbon option")
            path=LineString(spec["points"]);proj=spec.get("projection",.45);thick=spec.get("thickness",.065)
            lo=z+spec["height"];hi=lo+thick
            if not path.is_simple or len(path.coords)<2 or not .15<=proj<=.8 or not .035<=thick<=.15:
                raise ValueError(name+": invalid ribbon section")
            if path.difference(inside.boundary.buffer(1e-6)).length>1e-6:
                raise ValueError(name+": ribbon must follow exterior boundary")
            signs=[]
            for a,b in zip(path.coords,list(path.coords)[1:]):
                edge=LineString([a,b]);u,v=(b[0]-a[0])/edge.length,(b[1]-a[1])/edge.length
                if edge.length<proj*1.5:raise ValueError(name+": short ribbon segment")
                q=edge.interpolate(.5,normalized=True)
                signs.append(-1 if inside.covers(Point(q.x-v*.015,q.y+u*.015)) else 1)
            if len(set(signs))!=1:raise ValueError(name+": inconsistent outward ribbon")
            sign=signs[0];A=sign*t/2;C=sign*(t/2+proj)
            data=junction_sweep([(*q,lo) for q in path.coords],[(A,0),(C,0),(C,thick),(A,thick)],
                                upright=True,join="mitre",mitre_limit=3)
            mesh=tm.Trimesh(data["vertices"],data["faces"],process=False)
            field=cross_section(mesh,(lo+hi)/2)
            verify(name,field,lo,hi)
            # Every metre of the mitred inner edge must be supported.
            expected=path.offset_curve(sign*t/2,join_style="mitre",mitre_limit=3)
            backing=wall.difference(union(q for _,q,L,H in cuts if z+L<(lo+hi)/2<z+H))
            if expected.difference(backing.buffer(.0001)).length>1e-4:
                raise ValueError(name+": ribbon crosses opening or lacks continuous backing")
            emit(B,identity,name+" joined ribbon",data,z,"SolarShade","facade")
            coords=list(path.coords)
            if len(coords)>2:
                i=len(coords)//2;q=coords[i]
                segments=[(coords[i-1],q),(q,coords[i+1])]
            else:
                q=path.interpolate(.5,normalized=True).coords[0];segments=[tuple(coords)]
            dx=dy=0.
            for a,b in segments:
                L=math.dist(a,b)
                dx-=sign*(b[1]-a[1])/L
                dy+=sign*(b[0]-a[0])/L
            length=math.hypot(dx,dy)
            eye=[q[0]+5.5*dx/length,q[1]+5.5*dy/length,lo+.30]
            target=[q[0],q[1],lo-.6]
            count=1;junctions=data["junctions"]
        else:raise ValueError(name+": unknown solar shade kind")
        recipe.setdefault("solar_shade_result",[]).append(dict(name=name,kind=kind,components=count,junctions=junctions))
        recipe.setdefault("solar_shade_reviews",[]).append(dict(name=name,eye=eye,target=target,lens=28))

"""Joined pitched roof glazing and raked glazed perimeter closures.

All plan coordinates are local metres; roof course spacing in the slope
axis is measured on the actual inclined surface. The receiver retains
its deck bearing ring and an open ceiling below the glazed pavilion.
"""
import math
from shapely.geometry import box, Polygon
from shapely import set_precision
from agentmesh.architectural_detail import gable_height
from build import prism, pieces, union


def grid(L,W,wall,section,options):
    """Return two disjoint planar grids plus a continuous ridge section."""
    allowed={"frame_width","mullion_pitch","slope_pitch","glass_depth","closure_pitch"}
    if not isinstance(options,dict) or set(options)-allowed:
        raise ValueError("Unknown glazed roof option")
    w=options.get("frame_width",.065);pitch=options.get("mullion_pitch",1.2)
    slope_pitch=options.get("slope_pitch",1.2);glass=options.get("glass_depth",.024)
    closure_pitch=options.get("closure_pitch",1.2)
    if not all(math.isfinite(v) for v in (w,pitch,slope_pitch,glass,closure_pitch)) or not (
            .045<=w<=.12 and .5<=pitch<=2.4 and .5<=slope_pitch<=2.4 and
            .012<=glass<=.04 and glass+.012<section["skin_depth"] and .5<=closure_pitch<=2.4):
        raise ValueError("Invalid glazed roof dimensions")
    scale=math.hypot(1,section["slope"])
    ridge=round(w/2/scale,7)
    def intervals(a,b,p,rail):
        n=max(1,math.ceil((b-a)/p))
        cuts=[a+(b-a)*i/n for i in range(n+1)]
        out=[(x+(rail/2 if i else 0),y-(rail/2 if i+1<n else 0))
             for i,(x,y) in enumerate(zip(cuts,cuts[1:]))]
        if any(y-x<.14 for x,y in out):raise ValueError("Glazed roof bay too small")
        return out
    us=intervals(-L+wall,L-wall,pitch,w)
    halves=[]
    for sign in (-1,1):
        a,b=sorted((sign*ridge,sign*W));c,d=sorted((sign*(ridge+w/scale/2),sign*(W-wall)))
        vs=intervals(c,d,slope_pitch/scale,w/scale)
        cells=[set_precision(box(x,y,X,Y),1e-7) for x,X in us for y,Y in vs]
        field=set_precision(box(-L,a,L,b),1e-7)
        frame=field.difference(union(cells))
        halves.append((field,frame,cells))
    return dict(halves=halves,ridge=ridge,glass=glass,width=w,closure_pitch=closure_pitch)


def receive(B,spec,section,frame,L,W,wall,local,inner,opening,datum,z,h,
            recipe,add,bearing,generated):
    if not spec.get("open_interior") or spec.get("skylights") or spec.get("clerestories"):
        raise ValueError("Glazed roof requires open interior and replaces skylights/clerestories")
    p=grid(L,W,wall,section,spec["glazed_roof"])
    name=spec["name"];w=p["width"];g=p["glass"]
    underside=lambda v:gable_height(section,v)
    top=lambda v:underside(v)+section["skin_depth"]
    zero=lambda v:0.
    sill=lambda v:w
    head=lambda v:underside(v)-w
    if section["eave_height"]<2*w+.15:raise ValueError("Glazed closure too short")
    count=0;roof_panes=0;closure_panes=0
    samples=recipe["roof_glazing_samples"];interior=recipe["open_roof_samples"]
    # A single ridge extrusion has an explicit bend at v=0. No coplanar
    # caps or duplicate ridge rail from the two roof planes.
    r=p["ridge"]
    ridge=Polygon([(-r,underside(-r)),(0,underside(0)),(r,underside(r)),
                   (r,top(r)),(0,top(0)),(-r,top(-r))])
    mesh=prism(next(pieces(ridge)),-L,L)
    mesh.vertices=[(*frame.xy(u,v),datum+Z) for v,Z,u in mesh.vertices]
    if mesh.volume<0:mesh.invert()
    B.add(name+" shared ridge rail","IfcMember",None,0,0,z,"pitched_roof","Frame",meshes=[mesh]);count+=1
    def emit(label,shape,lo,hi,role,cls="IfcMember"):
        nonlocal count
        obj=add(label,cls,shape,lo,hi,role);count+=1
        return obj
    low=lambda v:top(v)-.012-g
    high=lambda v:top(v)-.012
    for i,(field,rails,cells) in enumerate(p["halves"]):
        emit(f"slope {i+1} joined grid",rails,underside,top,"Frame")
        for j,cell in enumerate(cells):
            pane=cell.buffer(-.004,join_style="mitre")
            emit(f"slope {i+1} gasket {j+1}",cell.difference(pane),low,high,"GlazingSeal")
            emit(f"slope {i+1} pane {j+1}",pane,low,high,"Glass","IfcPlate");roof_panes+=1
            q=pane.centroid;xy=frame.xy(q.x,q.y)
            samples.append(dict(name=name,origin=[*xy,datum+top(q.y)+.20],direction=[0,0,-1],distance=.45,expected="Glass"))
            if opening.buffer(-.005).covers(q):
                interior.append(dict(name=name,xy=xy,origin_z=z+h-.30,target_z=datum+low(q.y),expected="Glass"))
        q=rails.representative_point();xy=frame.xy(q.x,q.y)
        recipe["pitched_roof_samples"].append(dict(name=name,xy=xy,top=datum+top(q.y)))
    # Glazed closure sill is continuous per planar half; its head follows
    # the actual roof underside, meeting the opaque perimeter grid rail.
    ring=local.difference(inner)
    for i,half in enumerate((box(-L,-W,L,0),box(-L,0,L,W))):
        field=ring.intersection(half)
        obj=emit(f"closure {i+1} sill",field,zero,sill,"Frame");bearing(obj,field)
        emit(f"closure {i+1} raked head",field,head,underside,"Frame")
        # Four sides are laid out without overlapping corners. Gable ends
        # own the corner posts; eave side spans between them.
        a,b=half.bounds[1],half.bounds[3]
        sides=[("end left",-L,-L+wall,a,b,False),("end right",L-wall,L,a,b,False),
               ("eave",-L+wall,L-wall,a if i==0 else b-wall,a+wall if i==0 else b,True)]
        for label,x,X,y,Y,along_u in sides:
            lo,hi=(x,X) if along_u else (y,Y)
            n=max(1,math.ceil((hi-lo)/p["closure_pitch"]))
            cuts=[lo+(hi-lo)*j/n for j in range(n+1)]
            def part(A,C,thin=False):
                if along_u:
                    m=(y+Y)/2;return box(A,m-g/2 if thin else y,C,m+g/2 if thin else Y)
                m=(x+X)/2;return box(m-g/2 if thin else x,A,m+g/2 if thin else X,C)
            bays=[]
            for j,(A,C) in enumerate(zip(cuts,cuts[1:])):
                A+=w if j==0 else w/2;C-=w if j==n-1 else w/2
                if C-A<.12:raise ValueError("Glazed closure bay too small")
                bays.append((A,C))
            body=box(x,y,X,Y)
            emit(f"closure {i+1} {label} posts",body.difference(union(part(A,C) for A,C in bays)),sill,head,"Frame")
            for j,(A,C) in enumerate(bays):
                pane=part(A,C,True)
                emit(f"closure {i+1} {label} pane {j+1}",pane,sill,head,"Glass","IfcPlate");closure_panes+=1
                q=pane.centroid
                if along_u:dx,dy=0,(-1 if i==0 else 1)
                else:dx,dy=(-1 if label=="end left" else 1),0
                c,s=frame.axes;direction=(-c*dx+s*dy,-s*dx-c*dy,0)
                xy=frame.xy(q.x+dx*(wall/2+.10),q.y+dy*(wall/2+.10))
                samples.append(dict(name=name,origin=[*xy,datum+(sill(q.y)+head(q.y))/2],direction=direction,distance=wall+.25,expected="Glass"))
        air=opening.intersection(half)
        add(f"exposed roof air {i+1}","IfcSpace",air,lambda v:-recipe["roof_depth"],underside,None,"space")
    recipe.setdefault("glazed_roof_reviews",[]).append(dict(name=name,
        eye=[*frame.xy(L+3,W+4),datum+section["ridge_height"]+2.5],
        target=[*frame.xy(0,0),datum+section["eave_height"]*.7],
        interior_eye=[*frame.xy(-L*.63,-W*.45),z+1.65],
        interior_target=[*frame.xy(L*.25,W*.18),datum+section["ridge_height"]*.7]))
    generated.append(dict(name=name,type="glazed_gable_roof",components=count,open_interior=True,
                          roof_panes=roof_panes,closure_panes=closure_panes,shared_ridge_rails=1,
                          ridge_elevation=datum+top(0),camera_target=list(frame.xy(0,0))))

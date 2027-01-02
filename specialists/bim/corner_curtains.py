"""Full-height multi-plane curtain wall receiver on resolved exterior boundaries."""
import math
from shapely.geometry import LineString, Point, box, Polygon
from shapely import orient_polygons
from build import union, prism
from profile_trim import emit
from agentmesh.corner_curtain import plan
from agentmesh.curves import junction_sweep


def prepare(recipe,indoor,wall,cuts,h):
    """Reserve the wall band once, including the actual mitred corner."""
    inside=union(indoor.values());t=recipe['wall_thickness'];out=[]
    names={name for name,*_ in cuts}
    for spec in recipe.get('corner_curtain_walls',[]):
        name=spec['name'];room=spec['room']
        if name in names or room not in indoor or set(spec)-{'name','room','points','width','depth','glass','pitch','transoms','opaque_rows','fins','slab_edge'}:
            raise ValueError('Invalid or duplicate corner curtain wall')
        path=LineString(spec['points'])
        boundary=inside.boundary.intersection(indoor[room].boundary)
        if path.difference(boundary.buffer(1e-6)).length>1e-6:
            raise ValueError(name+': path must lie on resolved exterior room boundary')
        signs=[]
        for a,b in zip(path.coords,list(path.coords)[1:]):
            L=math.dist(a,b)
            if L<.65:raise ValueError(name+': short leg')
            u,v=(b[0]-a[0])/L,(b[1]-a[1])/L
            x,y=(a[0]+b[0])/2,(a[1]+b[1])/2
            signs.append(-1 if inside.covers(Point(x-v*.01,y+u*.01)) else 1)
        if len(set(signs))!=1:raise ValueError(name+': inconsistent exterior side')
        options={k:v for k,v in spec.items() if k not in ('name','room','points','slab_edge')}
        p=plan(spec['points'],h,outward=signs[0],**options)
        if p['depth']>t-.02:raise ValueError(name+': frame exceeds wall section')
        cut=path.buffer(t/2,cap_style='flat',join_style='mitre',mitre_limit=2.5)
        if cut.difference(wall).area>1e-6 or any(cut.intersection(g).area>1e-7 for _,g,_,_ in [*cuts,*out]):
            raise ValueError(name+': opening crosses another aperture or wall section')
        if any(cut.intersection(g.buffer(t/2)).area>1e-7 for key,g in indoor.items() if key!=room):
            raise ValueError(name+': opening crosses another room junction')
        edge_depth=spec.get('slab_edge',0.)
        if edge_depth and not .018<=edge_depth<=.08:
            raise ValueError(name+': invalid slab-edge cover depth')
        # End posts need a structural jamb; forbid cutting an additional wall junction.
        for a,b in ((path.coords[0],path.coords[1]),(path.coords[-1],path.coords[-2])):
            L=math.dist(a,b);u,v=(b[0]-a[0])/L,(b[1]-a[1])/L
            seat=LineString([a,(a[0]-u*.12,a[1]-v*.12)])
            pad=seat.buffer(t/2,cap_style='flat')
            if seat.difference(boundary.buffer(1e-6)).length>1e-6 or pad.difference(wall).area>1e-6 or any(pad.intersection(g).area>1e-7 for _,g,_,_ in [*cuts,*out]):
                raise ValueError(name+': missing terminal jamb')
        out.append((name,cut,0.,h));names.add(name)
    return out


def receive(B,identity,recipe,indoor,wall,cuts,z,h):
    inside=union(indoor.values());t=recipe['wall_thickness']
    for spec in recipe.get('corner_curtain_walls',[]):
        name=spec['name'];pts=spec['points'];a,b=pts[:2]
        L=math.dist(a,b);u,v=(b[0]-a[0])/L,(b[1]-a[1])/L
        x,y=(a[0]+b[0])/2,(a[1]+b[1])/2
        side=-1 if inside.covers(Point(x-v*.01,y+u*.01)) else 1
        p=plan(pts,h,outward=side,**{k:v for k,v in spec.items() if k not in ('name','room','points','slab_edge')})
        cut=next(g for key,g,_,_ in cuts if key==name)
        for key,data in p['rails']:
            data['vertices']=[[x,y,Z+z] for x,y,Z in data['vertices']]
            emit(B,identity,name+' '+key,data,z,'Frame','profile_frame')
        fins=0
        for key,g,lo,hi,role in p['parts']:
            if role!='SolarShade' and g.difference(cut).area>1e-6:
                raise ValueError(name+': post leaves opening')
            if role=='SolarShade':
                # A fin must not hit solid backing beyond the reserved opening.
                if g.intersection(wall.difference(cut)).area>1e-7:
                    raise ValueError(name+': fin crosses solid wall')
                fins+=1
            B.add(identity(name+' '+key),'IfcMember',g,z+lo,z+hi,z,'curtain_member',role)
        for key,transform,r,role in p['panes']:
            outer=box(*r);inner=outer.buffer(-.004,join_style='mitre')
            u,n,v,m,x,y=transform
            def mesh(g):
                obj=prism(orient_polygons(g),-p['glass']/2,p['glass']/2)
                obj.vertices=[(x+u*s+n*q,y+v*s+m*q,H+z) for s,H,q in obj.vertices]
                if obj.volume<0:obj.invert()
                return obj
            B.add(identity(name+' '+key+' gasket'),'IfcMember',None,0,0,z,'glazing_seal','GlazingSeal',meshes=[mesh(outer.difference(inner))])
            B.add(identity(name+' '+key),'IfcMember',None,0,0,z,'curtain_infill',role,meshes=[mesh(inner)])
        edge=spec.get('slab_edge',0.)
        if edge:
            # The slab support is the same resolved wall band used by build.py.
            # Keep the continuous inner edge clear of floor voids.
            seat=p['path'].offset_curve(side*t/2,join_style='mitre',mitre_limit=2.5)
            voids=union(Polygon(q) for q in recipe.get('floor_voids',[]))
            support=union([inside,wall]).difference(voids)
            if seat.difference(support.buffer(1e-6)).length>1e-5:
                raise ValueError(name+': slab-edge cover lacks continuous backing')
            slab=recipe['slab_depth'];A=side*t/2;C=side*(t/2+edge)
            data=junction_sweep([(*q,z-slab) for q in pts],[(A,0),(C,0),(C,slab),(A,slab)],
                                upright=True,join='mitre',mitre_limit=2.5)
            emit(B,identity,name+' slab-edge cover',data,z,'Spandrel','profile_frame')
        for sample in p['samples']:
            sample['origin'][2]+=z
            recipe.setdefault('corner_curtain_samples',[]).append(sample)
        recipe.setdefault('corner_curtain_result',[]).append(dict(name=name,rails=len(p['rails']),corners=p['corners'],
            panes=sum(r[-1]=='Glass' for r in p['panes']),spandrels=sum(r[-1]=='Spandrel' for r in p['panes']),fins=fins,slab_edge=bool(edge)))
        # Camera looks toward the real corner from the exterior bisector.
        i=len(pts)//2;q=pts[i];dx=dy=0.
        for a,b in zip(pts,pts[1:]):
            L=math.dist(a,b);dx-=side*(b[1]-a[1])/L;dy+=side*(b[0]-a[0])/L
        length=math.hypot(dx,dy)
        if length>1e-6:
            recipe.setdefault('corner_curtain_reviews',[]).append(dict(name=name,
                eye=[q[0]+8*dx/length,q[1]+8*dy/length,z+h*.75],target=[*q,z+h*.53],lens=30))

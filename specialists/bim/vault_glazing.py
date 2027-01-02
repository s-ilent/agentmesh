"""Receive a faceted barrel vault into the existing open pitched-roof deck."""
import math
from shapely.geometry import box, Polygon
from agentmesh.barrel_vault import plan,height
from build import prism,pieces,union


def receive(B,spec,section,frame,L,W,wall,local,inner,opening,datum,z,h,
            recipe,add,bearing,generated):
    if not spec.get('open_interior') or spec.get('skylights') or spec.get('clerestories'):
        raise ValueError('Glazed vault requires an open interior and exclusive roof glazing')
    options=dict(spec['glazed_roof']);options.pop('shape')
    p=plan(2*L,2*W,section['eave_height'],section['skin_depth'],wall,**options)
    name=spec['name'];w=p['width'];g=p['glass'];d=p['depth']
    underside=lambda v:height(p,v)
    top=lambda v:underside(v)+d
    low=lambda v:top(v)-.012-g
    high=lambda v:top(v)-.012
    zero=lambda v:0.
    sill=lambda v:w
    head=lambda v:underside(v)-w
    count=roof_panes=closure_panes=0
    samples=recipe['roof_glazing_samples'];interior=recipe['open_roof_samples']
    def emit(label,shape,lo,hi,role,cls='IfcMember'):
        nonlocal count
        obj=add(label,cls,shape,lo,hi,role);count+=1
        return obj
    # Ribs are exact full-arch extrusions, with all facet bends carried
    # through the section. The longitudinal members butt against them.
    profile=Polygon(p['stations']+[(v,H+d) for v,H in reversed(p['stations'])])
    for i,(a,b) in enumerate(p['ribs']):
        mesh=prism(next(pieces(profile)),a,b)
        mesh.vertices=[(*frame.xy(u,v),datum+Z) for v,Z,u in mesh.vertices]
        if mesh.volume<0:mesh.invert()
        B.add(name+f' continuous arch rib {i+1}','IfcMember',None,0,0,z,'pitched_roof','Frame',meshes=[mesh]);count+=1
    # Shared transoms at each fold are bent extrusions, not two adjacent
    # overlapping rails. End transoms are also seated on the closure.
    bands=[(-W,p['facets'][0]['low'])]+[(a['high'],b['low']) for a,b in zip(p['facets'],p['facets'][1:])]+[(p['facets'][-1]['high'],W)]
    for i,(a,b) in enumerate(bands):
        vs=[a,*[v for v,_ in p['stations'] if a+1e-8<v<b-1e-8],b]
        shape=Polygon([(v,underside(v)) for v in vs]+[(v,top(v)) for v in reversed(vs)])
        for j,(A,C) in enumerate(p['bays']):
            mesh=prism(next(pieces(shape)),A,C)
            mesh.vertices=[(*frame.xy(u,v),datum+Z) for v,Z,u in mesh.vertices]
            if mesh.volume<0:mesh.invert()
            B.add(name+f' transom {i+1}-{j+1}','IfcMember',None,0,0,z,'pitched_roof','Frame',meshes=[mesh]);count+=1
    for i,f in enumerate(p['facets']):
        for j,(a,b) in enumerate(p['bays']):
            cell=box(a,f['low'],b,f['high'])
            # The gasket border is 4 mm on the actual inclined plane.
            pane=box(a+.004,f['low']+.004/f['scale'],b-.004,f['high']-.004/f['scale'])
            emit(f'facet {i+1} gasket {j+1}',cell.difference(pane),low,high,'GlazingSeal')
            emit(f'facet {i+1} pane {j+1}',pane,low,high,'Glass','IfcPlate');roof_panes+=1
            q=pane.centroid;xy=frame.xy(q.x,q.y)
            samples.append(dict(name=name,origin=[*xy,datum+top(q.y)+.20],direction=[0,0,-1],distance=.45,expected='Glass'))
            if opening.buffer(-.005).covers(q):
                interior.append(dict(name=name,xy=xy,origin_z=z+h-.30,target_z=datum+low(q.y),expected='Glass'))
        v=(f['a']+f['b'])/2
        recipe['pitched_roof_samples'].append(dict(name=name,xy=frame.xy(sum(p['ribs'][0])/2,v),top=datum+top(v)))
    ring=local.difference(inner)
    obj=emit('continuous closure sill',ring,zero,sill,'Frame');bearing(obj,ring)
    # Closure is split at the actual chord breakpoints, avoiding warped
    # triangulation across changes in slope. Ends own the corner posts.
    for i,f in enumerate(p['facets']):
        a,b=f['a'],f['b'];field=ring.intersection(box(-L,a,L,b))
        emit(f'closure {i+1} raked head',field,head,underside,'Frame')
        sides=[('end left',-L,-L+wall,a,b,False),('end right',L-wall,L,a,b,False)]
        if i==0:sides.append(('eave',-L+wall,L-wall,-W,-W+wall,True))
        if i==len(p['facets'])-1:sides.append(('eave',-L+wall,L-wall,W-wall,W,True))
        for label,x,X,y,Y,along_u in sides:
            A,C=(x,X) if along_u else (y,Y)
            n=max(1,math.ceil((C-A)/p['closure_pitch']))
            cuts=[A+(C-A)*j/n for j in range(n+1)]
            def part(a,b,thin=False):
                if along_u:
                    m=(y+Y)/2;return box(a,m-g/2 if thin else y,b,m+g/2 if thin else Y)
                m=(x+X)/2;return box(m-g/2 if thin else x,a,m+g/2 if thin else X,b)
            bays=[(a+(w if j==0 and along_u else w/2),b-(w if j==n-1 and along_u else w/2)) for j,(a,b) in enumerate(zip(cuts,cuts[1:]))]
            if any(b-a<.12 for a,b in bays):raise ValueError('Vault closure bay too small')
            emit(f'closure {i+1} {label} posts',box(x,y,X,Y).difference(union(part(a,b) for a,b in bays)),sill,head,'Frame')
            for j,(a,b) in enumerate(bays):
                pane=part(a,b,True)
                emit(f'closure {i+1} {label} pane {j+1}',pane,sill,head,'Glass','IfcPlate');closure_panes+=1
                q=pane.centroid
                if along_u:dx,dy=0,(-1 if i==0 else 1)
                else:dx,dy=(-1 if label=='end left' else 1),0
                c,s=frame.axes;direction=(-c*dx+s*dy,-s*dx-c*dy,0)
                xy=frame.xy(q.x+dx*(wall/2+.10),q.y+dy*(wall/2+.10))
                samples.append(dict(name=name,origin=[*xy,datum+(sill(q.y)+head(q.y))/2],direction=direction,distance=wall+.25,expected='Glass'))
        air=opening.intersection(box(-L,f['a'],L,f['b']))
        if air.area>1e-8:add(f'exposed vault air {i+1}','IfcSpace',air,lambda v:-recipe['roof_depth'],underside,None,'space')
    crown=top(0)
    recipe.setdefault('glazed_roof_reviews',[]).append(dict(name=name,
        eye=[*frame.xy(L+3,W+4),datum+crown+2.5],target=[*frame.xy(0,0),datum+crown*.45],
        interior_eye=[*frame.xy(-L*.63,-W*.45),z+1.65],interior_target=[*frame.xy(L*.25,W*.18),datum+crown*.7]))
    generated.append(dict(name=name,type='glazed_barrel_vault',components=count,open_interior=True,
                          roof_panes=roof_panes,closure_panes=closure_panes,facets=len(p['facets']),
                          arch_ribs=len(p['ribs']),ridge_elevation=datum+crown,camera_target=list(frame.xy(0,0))))

"""Fit pocket doors to resolved lightweight wall sections before IFC cutting."""
import math
import trimesh as tm
from shapely.geometry import box,LineString,mapping
from shapely.affinity import affine_transform
from shapely import set_precision
from agentmesh.assembly_hardware import pocket_door_plan,pocket_door_meshes,door_mechanisms
from build import union


def prepare(recipe,indoor,wall,cuts,custom_walls,frame_width):
    """Reserve the actual void in the wall before the wall layers are emitted."""
    rules=door_mechanisms(recipe)
    result=[]
    for a in recipe.get('apertures',[]):
        if rules.get(a['name'],{}).get('kind')!='pocket':continue
        name=a['name'];owners=a['rooms'];t=a['wall_thickness']
        if a['assembly']!='door' or a.get('sill',0)!=0 or not set(owners)<=set(indoor):
            raise ValueError(name+': pocket door needs a floor-level interior opening')
        # Restrict to the explicitly declared non-structural stud section.
        rule=next((q for q in recipe.get('wall_sections',[]) if set(q['rooms'])==set(owners)),None)
        if rule is None or rule.get('construction','stud')!='stud':
            raise ValueError(name+': pocket door requires an explicit stud wall section')
        owner=' / '.join(sorted(owners))
        section=next(q['outer'] for q in custom_walls if q['name']==owner)
        boundary=indoor[owners[0]].boundary.intersection(indoor[owners[1]].boundary)
        start,end=a['segment'];length=math.dist(start,end)
        plan=pocket_door_plan(length,a['head'],t,frame_width)
        if plan['track_top']>=recipe['clear_height']-.05:
            raise ValueError(name+': insufficient backing above pocket track')
        choice=None
        for flip in (False,True):
            (x,y),(X,Y)=(end,start) if flip else (start,end)
            u,v=(X-x)/length,(Y-y)/length
            matrix=[u,-v,v,u,x,y]
            def world(g):return set_precision(affine_transform(g,matrix),1e-7)
            run=world(box(-frame_width,-t/2,plan['pocket_end']+.045,t/2))
            # A straight continuous stud-wall run, not merely a strip of any wall.
            axis=LineString([(x-u*frame_width,y-v*frame_width),(x+u*(plan['pocket_end']+.045),y+v*(plan['pocket_end']+.045))])
            if axis.difference(boundary.buffer(1e-6)).length>1e-6:continue
            if run.difference(section.buffer(2e-7)).area>1e-7:continue
            extra=[(name+' '+c['name'],world(c['footprint']),c['bottom'],c['top']) for c in plan['cuts']]
            # Cavities may touch their own rough opening, but cannot overlap
            # an opening or services void of another assembly at any height.
            if any(min(H,h)>max(L,l)+1e-7 and g.intersection(q).area>1e-7
                   for _,g,L,H in extra for _,q,l,h in [*cuts,*result]):continue
            choice=(matrix,plan,extra,run);break
        if choice is None:raise ValueError(name+': no continuous uncut stud-wall parking run')
        matrix,plan,extra,run=choice
        a['pocket_matrix']=matrix
        a['pocket_reservation']=mapping(run)
        a['pocket_frame_keepout']=mapping(set_precision(affine_transform(
            box(-frame_width,-plan['face'],length+frame_width,plan['face']),matrix),1e-7))
        result.extend(extra)
    return result


def receive(B,identity,recipe,a,z,w,forbidden):
    from shapely.geometry import shape
    length=math.dist(*a['segment']);plan=pocket_door_plan(length,a['head'],a['wall_thickness'],w)
    matrix=a['pocket_matrix'];A,C,D,E,x,y=matrix
    def xyz(v):
        s,q,h=v;return [x+A*s+C*q,y+D*s+E*q,z+h]
    geometry=pocket_door_meshes(plan,glazed=a.get('leaf_material','glass')=='glass')
    reserve=union([shape(a['pocket_reservation']),shape(a['pocket_frame_keepout'])])
    if reserve.intersection(forbidden).area>1e-7:
        raise ValueError(a['name']+': pocket conflicts with another door or reserved structure')
    group=f"{z:g}/{a['name']}";pivot=xyz(geometry['controller']['pivot']);travel=-plan['travel']
    meta=dict(id=group,group=group,kind='translate',pivot=pivot,close_delta_m=[A*travel,D*travel,0.])
    for row in geometry['parts']:
        mesh=tm.Trimesh([xyz(v) for v in row['vertices']],row['faces'],process=False)
        if mesh.volume<0:mesh.invert()
        kind='door_leaf_frame' if row['name']=='door leaf' else 'door_hardware'
        obj=B.add(identity(a['name']+' '+row['name']),'IfcMember',None,0,0,z,kind,row['role'],meshes=[mesh])
        if row['moving']:B.products[obj.GlobalId]['door_motion']=meta
    recipe.setdefault('hardware_result',[]).append(dict(name=a['name'],mechanism='pocket',leaves=1,
        travel_m=plan['travel'],pocket_end_m=plan['pocket_end'],wall_thickness_m=a['wall_thickness'],group=group))
    a['resolved_leaf']=dict(operable=True,mechanism='pocket',leaves=1)
    recipe.setdefault('operable_door_reviews',[]).append(dict(id=group,ids=[group],label='pocket-'+a['name'],
        eye=xyz((length*.5,-1.9,1.35)),target=xyz((length*.5,0,a['head']*.5)),lens=18))
    # No obstruction in the clear doorway. The hidden leaf is wholly
    # within the wall; reserve the frame face at the opening for trim.
    return reserve

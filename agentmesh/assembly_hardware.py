"""Metric architectural hinge and seal sections.

Hinges are articulated visual assemblies in the current resolved open pose.
The separate pin and alternating knuckles have explicit radial/axial gaps.
"""
import math
from shapely.geometry import Point,box
from shapely import union_all,orient_polygons

def hinge_plan(width,leaf_face,frame_face):
    """Local station/room-side depth cross sections for a surface hinge."""
    if not all(math.isfinite(v) for v in (width,leaf_face,frame_face)) or width<.026 or leaf_face>-width+1e-8:
        raise ValueError("Invalid hinge seating geometry")
    radius=.007;offset=min(.016,width*.48)
    x=-width+offset;y=frame_face+.012
    barrel=Point(x,y).buffer(radius,quad_segs=8)
    bore=Point(x,y).buffer(.0035,quad_segs=8)
    pin=Point(x,y).buffer(.003,quad_segs=8)
    fixed=union_all([barrel,box(x-.005,frame_face,x+.005,y)]).difference(bore)
    moving=union_all([barrel,box(leaf_face,y-.0035,x,y+.0035)]).difference(bore)
    return tuple(orient_polygons(g) for g in (fixed,moving,pin))

def hinge_courses(width,leaf_face,frame_face,center,height=.082):
    fixed,moving,pin=hinge_plan(width,leaf_face,frame_face)
    lo=center-height/2;hi=center+height/2
    return [("lower knuckle",fixed,lo,center-.0145),
            ("moving knuckle",moving,center-.0135,center+.0135),
            ("upper knuckle",fixed,center+.0145,hi),
            ("pin",pin,lo-.001,hi+.001)]

def pane_seal(rect,seat_depth,*,width=.009,thickness=.0008):
    """Continuous rectangular gasket on both pane faces, in the rebate gap."""
    x,y,X,Y=rect
    if min(X-x,Y-y)<=2*width or not 0<thickness<.001 or seat_depth<=0:
        raise ValueError("Invalid glazing gasket")
    region=orient_polygons(box(x+.0002,y+.0002,X-.0002,Y-.0002)
                          .difference(box(x+width,y+width,X-width,Y-width)))
    return [(region,-seat_depth/2-thickness,-seat_depth/2),
            (region,seat_depth/2,seat_depth/2+thickness)]

def rail_seal():
    """U gasket inside the existing 36 mm channel, for 18 mm glass."""
    return [(-.0178,.0042),(.0178,.0042),(.0178,.029),
            (.009,.029),(.009,.006),(-.009,.006),(-.009,.029),(-.0178,.029)]


def operable_door_plan(span,head,frame_width,wall_thickness,*,meeting=False):
    """Full-span closed leaf and ninety-degree hinge schedule, in metres.

    Local x runs from the hinge-side clear jamb to the latch-side jamb.
    Positive y faces the room into which the leaf swings. The axis sits
    just outside the exposed jamb face so the leaf clears the frame.
    """
    import shapely as sh
    from shapely.geometry import Polygon
    from shapely.affinity import rotate
    if not all(math.isfinite(v) for v in (span,head,frame_width,wall_thickness)) or not (
            (.60 if meeting else .75)<=span<=2.05 and 1.95<=head<=2.8 and frame_width>=.026 and wall_thickness>=.085):
        raise ValueError("Unsupported operable door dimensions")
    face=(wall_thickness+.035)/2;back=face-.045
    pivot=(-.008,face+.010);gap=.004
    leaf=box(gap,back,span-gap,face)
    pull=box(span-.033,face,span-.017,face+.024)
    latch=box(span-gap,back+.008,span-.0035,face-.008)
    stop_depth=.012;stop_width=.012
    stops=[box(0,back-stop_depth,stop_width,back),
           box(span-stop_width,back-stop_depth,span,back)]
    frame=union_all([box(-frame_width,-face,0,face),box(span,-face,span+frame_width,face)])
    barrel=Point(*pivot).buffer(.007,quad_segs=8)
    bore=Point(*pivot).buffer(.0035,quad_segs=8)
    fixed=union_all([barrel,box(pivot[0]-.005,face,pivot[0]+.005,pivot[1])]).difference(bore)
    moving=union_all([barrel,Polygon([pivot,(.006,face),(.024,face)])]).difference(bore)
    pin=Point(*pivot).buffer(.003,quad_segs=8)
    strike=box(span-.0015,back+.008,span,face-.008)
    if meeting:
        # No fictitious center jamb, strike or stop between two moving leaves.
        frame=box(-frame_width,-face,0,face);stops=stops[:1];strike=Polygon()
    stationary=union_all([frame,*stops,strike])
    footprint=union_all([leaf,pull,latch,moving])
    poses=[]
    for degree in range(91):
        g=rotate(footprint,degree,origin=pivot)
        if g.intersection(stationary).area>1e-9:
            raise ValueError("Door sweep intersects jamb/stop/strike")
        poses.append(g)
    # A one-degree chord error is under 0.1 mm at the maximum span.
    # Reserve a conservative additional millimetre in the receiver.
    sweep=union_all(poses).buffer(.001)
    return dict(pivot=pivot,leaf=leaf,face=face,back=back,gap=gap,pull=pull,
                latch=latch,strike=strike,stops=stops,fixed=fixed,moving=moving,
                pin=pin,sweep=sweep,open_footprint=poses[-1],
                poses_checked=len(poses),span=span,head=head,footprint=footprint)


def sliding_door_plan(span,head,wall_thickness,*,leaves=1,direction=1):
    """Surface-mounted sliding leaves, full travel, and one shared top track."""
    from shapely.affinity import translate
    if not all(math.isfinite(v) for v in (span,head,wall_thickness)) or not (
        .80<=span<=3.6 and 1.95<=head<=2.8 and .085<=wall_thickness<=.60 and
        leaves in (1,2) and direction in (-1,1)):
        raise ValueError("Unsupported sliding door dimensions")
    face=(wall_thickness+.035)/2
    back=face+.025;front=back+.040
    # A clear 4 mm jamb gap and 4 mm center meeting gap.
    intervals=[(.004,span-.004)] if leaves==1 else [(.004,span/2-.002),(span/2+.002,span-.004)]
    result=[]
    for i,(x,X) in enumerate(intervals):
        sign=direction if leaves==1 else (-1 if i==0 else 1)
        travel=(-X-.012 if sign<0 else span-x+.012)
        closed=box(x,back,X,front+.024)
        opened=translate(closed,xoff=travel)
        swept=box(min(x,x+travel),back,max(X,X+travel),front+.024)
        result.append(dict(closed=(x,X),travel=travel,sweep=swept,opened=opened))
    low=min(v["sweep"].bounds[0] for v in result)-.045
    high=max(v["sweep"].bounds[2] for v in result)+.045
    if leaves==2 and result[0]["sweep"].intersection(result[1]["sweep"]).area>1e-9:
        raise ValueError("Bi-parting leaf envelopes cross")
    # Track lies above the doorway, with a real downward-facing slot.
    # The leaf and carriage share this same lateral center.
    mid=(back+front)/2
    return dict(leaves=result,span=span,head=head,back=back,front=front,face=face,mid=mid,
                track=(low,high),track_depth=.066,sweep=union_all([v["sweep"] for v in result]))


def paired_hinged_plan(span,head,frame_width,wall_thickness,*,split=.5):
    """Two opposed hinges, checked simultaneously through the full swing.

    Width split refers to the finished opening, not leaf width. The
    center meeting clearance is 8 mm in the closed pose. No center post
    is invented. Both leaves open into the same room.
    """
    from shapely.affinity import affine_transform,rotate
    if not math.isfinite(split) or not .25<=split<=.75:
        raise ValueError("Invalid paired door split")
    widths=(span*split,span*(1-split))
    plans=[operable_door_plan(w,head,frame_width,wall_thickness,meeting=True) for w in widths]
    mirror=[-1,0,0,1,span,0]
    for degree in range(91):
        left=rotate(plans[0]["footprint"],degree,origin=plans[0]["pivot"])
        right=affine_transform(rotate(plans[1]["footprint"],degree,origin=plans[1]["pivot"]),mirror)
        if left.intersection(right).area>1e-9:
            raise ValueError("Paired door leaves intersect in simultaneous swing")
    return plans


def door_mechanisms(recipe):
    """Canonical recipe interface, retaining legacy hinged/sliding options."""
    result={}
    def add(name,kind,leaves,split=.5):
        if not isinstance(name,str) or not name or name in result:
            raise ValueError("Duplicate or invalid door mechanism aperture")
        if kind not in ("hinged","sliding","pocket","folding","movable") or type(leaves) is not int or leaves not in ((2,4,6,8) if kind=="folding" else tuple(range(2,9)) if kind=="movable" else (1,2)):
            raise ValueError("Unsupported door mechanism or leaf count")
        if isinstance(split,bool) or not isinstance(split,(float,int)) or not math.isfinite(split) or not .25<=split<=.75:
            raise ValueError("Invalid door width split")
        if kind=="pocket" and leaves!=1:raise ValueError("Pocket door supports one leaf")
        if (kind!="hinged" or leaves!=2) and split!=.5:
            raise ValueError("Width split only supported for paired hinges")
        result[name]=dict(kind=kind,leaves=leaves,split=split)
    old=recipe.get("operable_doors",[])
    slides=recipe.get("sliding_doors",{})
    current=recipe.get("door_mechanisms",{})
    if not isinstance(old,list) or not isinstance(slides,dict) or not isinstance(current,dict):
        raise ValueError("Invalid door mechanism recipe")
    for name in old:add(name,"hinged",1)
    for name,leaves in slides.items():add(name,"sliding",leaves)
    for name,spec in current.items():
        if not isinstance(spec,dict) or set(spec)-{"kind","leaves","split"} or "kind" not in spec:
            raise ValueError("Door mechanism requires kind, optional leaves and split")
        add(name,spec["kind"],spec.get("leaves",1),spec.get("split",.5))
    return result


def pocket_door_plan(span,head,wall_thickness,frame_width=.055):
    """Single pocket door inside a non-load-bearing partition, in metres.

    X runs from the latch jamb toward the pocket, Y across the wall, Z up.
    The authored doorway is the finished clear span. Cuts are disjoint,
    allowing a BIM receiver to apply them to every wall layer without
    subtracting the same volume twice. The receiver must separately prove
    the entire parking run lies on a suitable uninterrupted partition.
    """
    if not all(math.isfinite(v) for v in (span,head,wall_thickness,frame_width)) or not (
            .75<=span<=1.8 and 1.95<=head<=2.7 and .13<=wall_thickness<=.30
            and .035<=frame_width<=.065):
        raise ValueError('Pocket door requires a suitable nonstructural partition and aperture')
    from shapely.affinity import translate
    gap=.004;leaf_half=.022;slot_half=.036
    face=(wall_thickness+.035)/2
    rough_head=head+frame_width;track_top=head+.090
    travel=span+.008
    parked_end=span-gap+travel
    end=parked_end+.065
    if wall_thickness/2-slot_half<.028:
        raise ValueError('Insufficient remaining pocket wall thickness')
    # A central slot through the pocket-side frame, with solid cheeks.
    # The floor under the wall is retained (the cavity starts at 4 mm).
    cavity=box(span+frame_width,-slot_half,end,slot_half)
    head_recess=box(.010,-slot_half,span+frame_width,slot_half)
    cuts=[dict(name='parking cavity',footprint=cavity,bottom=.004,top=track_top),
          dict(name='track recess',footprint=head_recess,bottom=rough_head,top=track_top)]
    closed=box(gap,-leaf_half,span-gap,leaf_half)
    opened=translate(closed,xoff=travel)
    sweep=box(gap,-leaf_half,parked_end,leaf_half)
    return dict(span=span,head=head,wall_thickness=wall_thickness,frame_width=frame_width,
                face=face,leaf_half=leaf_half,slot_half=slot_half,gap=gap,
                rough_head=rough_head,track_top=track_top,pocket_end=end,travel=travel,
                cuts=cuts,closed=closed,opened=opened,sweep=sweep,
                track_start=.010,track_end=end-.010)


def pocket_door_meshes(plan,*,glazed=True):
    """Actual local solid meshes for a pocket-door assembly.

    Reuse scheduled profile sweeps for the welded split-jamb frame and
    recessed pulls, and profile extrusion for the slotted rail. Geometry
    is returned in the fully parked pose; moving parts share one physical
    translation origin. The partition itself is owned by the BIM receiver.
    """
    import numpy as np
    import trimesh as tm
    from shapely.geometry import Polygon
    from agentmesh.curves import junction_section_sweep,connected_triangle_shell
    from agentmesh.profiles import extrude
    p=plan;s=p['span'];h=p['head'];w=p['frame_width'];f=p['face'];c=p['slot_half'];a=p['leaf_half']
    parts=[]
    def emit(name,data,role,*,moving=False,permute=None):
        vertices=np.asarray(data['vertices'],float)
        if permute is not None:vertices=vertices[:,permute]
        if moving:vertices[:,0]+=p['travel']
        mesh=tm.Trimesh(vertices,data['faces'],process=False)
        if mesh.volume<0:mesh.invert()
        if not (mesh.is_watertight and mesh.is_winding_consistent and connected_triangle_shell(mesh.faces)):
            raise ValueError(name+': invalid pocket door solid')
        parts.append(dict(name=name,role=role,moving=moving,vertices=mesh.vertices.tolist(),faces=mesh.faces.tolist()))
    def planar(name,region,lo,hi,role,*,moving=False):
        emit(name,extrude(region,hi-lo,z_m=(lo+hi)/2),role,moving=moving,permute=[0,2,1])
    # Both face trims and pocket jamb cheeks are fused to the continuous
    # latch jamb; the center section leaves the actual parking slot open.
    U=box(-w,0,s+w,h+w).difference(box(0,-.001,s,h))
    latch=box(-w,0,0,h+w)
    frame=junction_section_sweep([(0,f,0),(0,c,0),(0,-c,0),(0,-f,0)],
                                 [U,latch],[{0},{1},{0}])
    emit('split jamb and header frame',frame,'Frame')
    # Rail cross-section, downward-facing slot. Its top has actual
    # attachment pads above the opening and cavity, not floating brackets.
    rail=Polygon([(-.032,h+.012),(-.011,h+.012),(-.011,h+.022),(-.022,h+.022),
                  (-.022,h+.068),(.022,h+.068),(.022,h+.022),(.011,h+.022),
                  (.011,h+.012),(.032,h+.012),(.032,h+.078),(-.032,h+.078)])
    L,H=p['track_start'],p['track_end']
    emit('slotted overhead rail',extrude(rail,H-L,z_m=(L+H)/2),'Frame',permute=[2,0,1])
    for i,x in enumerate(np.linspace(L+.045,H-.045,max(2,math.ceil((H-L)/.65)+1))):
        planar(f'rail mount {i+1}',box(x-.018,h+.078,x+.018,p['track_top']),-.024,.024,'CabinetHardware')
    # A true recessed finger cup in each face of the leading stile.
    # The floor of the pocket is the remaining central leaf frame, not
    # an overlapping black rectangle; a separate inset liner seats on it.
    outer=box(p['gap'],.008,s-p['gap'],h-.016)
    glazing=box(.064,.14,s-.064,h-.09)
    base=outer.difference(glazing) if glazed else outer
    cup=box(.016,.91,.046,1.045)
    recessed=base.difference(cup)
    recess=.010
    leaf=junction_section_sweep([(0,a,0),(0,a-recess,0),(0,-a+recess,0),(0,-a,0)],
                                [base,recessed],[{1},{0},{1}])
    emit('door leaf',leaf,'Frame' if glazed else 'ScreenPanel',moving=True)
    if glazed:planar('glazing',glazing,-.012,.012,'Glass',moving=True)
    for i,sign in enumerate((-1,1)):
        lo,hi=sorted((sign*(a-recess),sign*(a-recess+.001)))
        planar(f'recessed pull liner {i+1}',cup.buffer(-.001),lo,hi,'CabinetHardware',moving=True)
    for i,x in enumerate((.14,s-.14)):
        planar(f'leaf hanger {i+1}',box(x-.008,h-.016,x+.008,h+.027),-.006,.006,'CabinetHardware',moving=True)
        planar(f'rail carriage {i+1}',box(x-.026,h+.027,x+.026,h+.061),-.019,.019,'CabinetHardware',moving=True)
    # A floor-mounted guide in the pocket, clear of the leaf's faces.
    for i,sign in enumerate((-1,1)):
        lo,hi=sorted((sign*(a+.002),sign*(a+.010)))
        planar(f'floor guide {i+1}',box(s+w+.008,.004,s+w+.065,.032),lo,hi,'CabinetHardware')
    return dict(parts=parts,controller=dict(kind='translate',pivot=[p['travel']+s/2,0.,0.],
                close_delta_m=[-p['travel'],0.,0.]),initial_pose='open')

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


def operable_door_plan(span,head,frame_width,wall_thickness):
    """Full-span closed leaf and ninety-degree hinge schedule, in metres.

    Local x runs from the hinge-side clear jamb to the latch-side jamb.
    Positive y faces the room into which the leaf swings. The axis sits
    just outside the exposed jamb face so the leaf clears the frame.
    """
    import shapely as sh
    from shapely.geometry import Polygon
    from shapely.affinity import rotate
    if not all(math.isfinite(v) for v in (span,head,frame_width,wall_thickness)) or not (
            .75<=span<=2.05 and 1.95<=head<=2.8 and frame_width>=.026 and wall_thickness>=.085):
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
                poses_checked=len(poses),span=span,head=head)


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

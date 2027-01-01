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

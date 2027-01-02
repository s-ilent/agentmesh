"""Metric single-carrier operable wall, with a perpendicular parking rack.

A deterministic reverse-order deployment prevents one panel passing another.
The track is a connected plan network; the panels are not hinged together.
"""
import math
from shapely.geometry import box, LineString, Point
from shapely.affinity import rotate, translate
from shapely import union_all
from agentmesh.articulation import motion_pose


def movable_plan(span,head,leaves):
    if type(leaves) is not int or not 2<=leaves<=8 or not (
            math.isfinite(span) and math.isfinite(head) and 1.95<=head<=3.2):
        raise ValueError("Unsupported movable partition dimensions")
    jamb=.026; depth=.072; gap=.008
    pitch=(span-2*jamb)/leaves
    if not .45<=pitch<=1.20:raise ValueError("Movable leaf pitch must be .45–1.20 m")
    x=jamb+pitch/2
    # Clear the partition face before turning. Keep the turn envelope
    # clear of the nearest parked panel and provide a handling gap.
    bay_y=max(.85,pitch*.65+.20)
    nearest=x+pitch/2+.12
    stack_pitch=depth+.042
    stations=[nearest+(leaves-1-i)*stack_pitch for i in range(leaves)]
    track=union_all([LineString([(jamb+.016,0),(span-jamb-.016,0)]),
                     LineString([(x,0),(x,bay_y)]),
                     LineString([(x,bay_y),(stations[0]+.04,bay_y)])])
    panel=box(-pitch/2+gap/2,-depth/2,pitch/2-gap/2,depth/2)
    # Edge seal envelope and flush recessed handles are contained in this
    # conservative body. Allow 2 mm on each edge for resilient seals.
    body=panel.buffer(.002,join_style="mitre")
    paths=[]
    for i,park in enumerate(stations):
        # Open is f=0. Far-end closed leaf goes first; nearest parked
        # leaf is therefore removed before any leaf behind it.
        begin=(leaves-1-i)/leaves; step=1/(4*leaves)
        poses=[(0.,park,bay_y,0.),(begin,park,bay_y,0.),
               (begin+step,x,bay_y,0.),
               (begin+2*step,x,bay_y,-math.pi/2),
               (begin+3*step,x,0.,-math.pi/2),
               (begin+4*step,x+i*pitch,0.,-math.pi/2),
               (1.,x+i*pitch,0.,-math.pi/2)]
        paths.append([list(k) for j,k in enumerate(poses) if j==0 or k[0]>poses[j-1][0]+1e-12])
    # Mesh is authored in the parked orientation (local +Y length).
    parked=rotate(body,90,origin=(0,0))
    sweep=[]
    for sample in range(leaves*4*24+1):
        f=sample/(leaves*4*24)
        fields=[]
        for keys in paths:
            pos,angle=motion_pose(dict(kind="path",pivot=[keys[0][1],keys[0][2],0],keys=keys),f)
            g=translate(rotate(parked,angle,use_radians=True,origin=(0,0)),*pos[:2])
            fields.append(g)
        if any(g.intersection(h).area>1e-9 for i,g in enumerate(fields) for h in fields[i+1:]):
            raise ValueError("Movable panels intersect during deployment")
        sweep.extend(fields)
    return dict(span=span,head=head,leaves=leaves,pitch=pitch,depth=depth,jamb=jamb,
                gap=gap,track=track,paths=paths,stations=stations,bay_y=bay_y,
                junction=x,sweep=union_all(sweep).buffer(.003),
                parking_bounds=union_all([translate(parked,s,bay_y) for s in stations]).bounds)


def track_layers(network,head):
    """Connected roof/channel/lip regions; junctions share one free bore.

    Each horizontal course is unioned before meshing, so branches do not
    introduce internal walls, doubled lips or overlapping track sections.
    """
    outer=network.buffer(.038,cap_style="square",join_style="mitre")
    bore=network.buffer(.025,cap_style="round",join_style="round")
    slot=network.buffer(.011,cap_style="round",join_style="round")
    return [("track roof",outer,head-.012,head),
            ("track channel",outer.difference(bore),head-.065,head-.012),
            ("track lips",outer.difference(slot),head-.075,head-.065)]


def panel_parts(plan,glazed=False):
    """Joined framed leaf with recessed solid or glazed infill and seals."""
    L=plan["pitch"];d=plan["depth"];h=plan["head"];g=plan["gap"]
    outer=box(-L/2+g/2,.012,L/2-g/2,h-.083)
    inner=box(-L/2+g/2+.045,.125,L/2-g/2-.045,h-.145)
    yield "frame",outer.difference(inner),"xz",-d/2,d/2,"Frame"
    yield "infill",inner,"xz",-d/2+.009,d/2-.009,"Glass" if glazed else "ScreenPanel"
    for label,x in (("left",-L/2+g/2),("right",L/2-g/2)):
        a,b=sorted((x,x+(-.002 if label=="left" else .002)))
        yield label+" seal",box(a,-.012,b,.012),"xy",.012,h-.083,"GlazingSeal"
    # Low-profile grip plates on the stile, fully inside the body depth;
    # a recessed grip is represented by the exposed inset infill finish.
    yield "bottom seal",box(-L/2+g/2,-.020,L/2-g/2,.020),"xy",.004,.012,"GlazingSeal"
    yield "top bracket",Point(0,0).buffer(.016,quad_segs=8),"xy",h-.083,h-.075,"CabinetHardware"
    yield "swivel stem",Point(0,0).buffer(.006,quad_segs=8),"xy",h-.075,h-.053,"CabinetHardware"
    yield "carrier",Point(0,0).buffer(.019,quad_segs=12),"xy",h-.053,h-.019,"CabinetHardware"

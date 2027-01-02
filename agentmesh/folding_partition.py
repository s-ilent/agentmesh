"""Reusable top-hung accordion partition with genuine offset hinge axes."""
import math
from shapely.geometry import box, Point, Polygon
from shapely.affinity import affine_transform
from shapely import union_all
from agentmesh.articulation import folding_link


def folding_plan(span, head, leaves):
    """Plan a one-sided even-leaf chain; all even hinges follow one rail."""
    if type(leaves) is not int or leaves not in (2,4,6,8) or not (
            math.isfinite(span) and math.isfinite(head) and 1.95 <= head <= 3.2):
        raise ValueError("Unsupported folding partition dimensions")
    depth=.044; start=.026; end=.026; gap=.006
    pitch=(span-start-end)/leaves
    if not .40 <= pitch <= 1.10:
        raise ValueError("Folding leaf pitch must be .40–1.10 m")
    # Stop before the parallel parked panels touch; allow a real finger gap.
    step=depth+.018
    angle=math.acos(step/math.hypot(pitch,depth))+math.atan2(depth,pitch)
    def matrix(i,a):
        x,y,r=folding_link(pitch,depth,a,i)
        c,s=math.cos(r),math.sin(r)
        return [c,-s,s,c,start+x,y+depth/2]
    def body(i):
        panel=box(.002,-depth if i%2==0 else 0,pitch-.002,0 if i%2==0 else depth)
        if i==leaves-1:
            panel=union_all([panel,box(pitch-.034,depth,pitch-.016,depth+.016)])
        return panel
    # Reserve the actual projected sweep at <1 degree spacing. The margin
    # covers the chord error and hinge hardware; not a structural certificate.
    poses=[]
    for j in range(121):
        a=angle*j/120
        fields=[affine_transform(body(i),matrix(i,a)) for i in range(leaves)]
        if any(g.intersection(h).area>1e-9 for i,g in enumerate(fields) for h in fields[i+1:]):
            raise ValueError("Folding panels intersect")
        if min(g.bounds[0] for g in fields)<0 or max(g.bounds[2] for g in fields)>span:
            raise ValueError("Folding leaf crosses jamb")
        poses.extend(fields)
    sweep=union_all(poses).buffer(.008)
    parking=max(start+leaves*step+.022,*(affine_transform(body(i),matrix(i,angle)).bounds[2] for i in range(leaves)))+.008
    return dict(span=span,head=head,leaves=leaves,depth=depth,start=start,end=end,
                gap=gap,pitch=pitch,angle=angle,step=step,sweep=sweep,parking=parking,
                matrix=matrix,body=body)


def slotted_track_section(head):
    """Downward-facing channel; top seats directly under the frame head."""
    return Polygon([(-.032,head-.075),(-.011,head-.075),(-.011,head-.065),
                    (-.022,head-.065),(-.022,head-.012),(.022,head-.012),
                    (.022,head-.065),(.011,head-.065),(.011,head-.075),
                    (.032,head-.075),(.032,head),(-.032,head)])


def folding_parts(plan, glazed=False):
    """Yield labelled metric prism regions (XY or XZ) in local hinge space.

    Each moving component identifies its link or track guide. Panel frames
    are single ring solids rather than intersecting rail/stile boxes.
    """
    p=plan;h=p["head"];d=p["depth"];g=p["gap"];L=p["pitch"];n=p["leaves"]
    # Local panel coordinates: pivot at start, positive or negative depth
    # according to the hinge face. Knuckles alternate axially at each joint.
    for i in range(n):
        sign=-1 if i%2==0 else 1
        y0,y1=sorted((0.,sign*d))
        outer=box(g,.010,L-g,h-.082)
        inner=box(g+.042,.12,L-g-.042,h-.142)
        yield (f"panel {i+1} frame",outer.difference(inner),"xz",y0,y1,"Frame",i,True)
        yield (f"panel {i+1} infill",inner,"xz",y0+.009,y1-.009,
               "Glass" if glazed else "ScreenPanel",i,True)
        # Narrow resilient edge seals close most of the 12 mm joint
        # without forcing the offset hinge barrel through the infill.
        mid=(y0+y1)/2
        for label,x,X in (("start",.002,g),("end",L-g,L-.002)):
            yield (f"panel {i+1} {label} seal",box(x,mid-.006,X,mid+.006),
                   "xy",.010,h-.082,"GlazingSeal",i,True)
        if i==n-1:
            for j,height in enumerate((.91,1.10)):
                yield (f"panel {i+1} pull mount {j+1}",box(L-.034,d,L-.016,d+.010),
                       "xy",height-.008,height+.008,"CabinetHardware",i,True)
            yield (f"panel {i+1} pull",box(L-.032,d+.010,L-.018,d+.016),
                   "xy",.902,1.108,"CabinetHardware",i,True)
        for j,f in enumerate((.17,.50,.83)):
            z=h*f
            for end in (False,True):
                if end and i==n-1:continue  # free leading edge has no inter-panel hinge
                # End hinge at the opposite face. Thin connecting blade
                # reaches the stile without overlapping its volume.
                x=L if end else 0.
                y=sign*d if end else 0.
                barrel=Point(x,y).buffer(.0055,quad_segs=8)
                bore=Point(x,y).buffer(.0028,quad_segs=8)
                blade=box(x-g if end else x,y-.002,x if end else x+g,y+.002)
                field=union_all([barrel,blade]).difference(bore)
                # End link owns outer knuckles; next link owns center.
                intervals=[(z-.032,z-.011),(z+.011,z+.032)] if end else [(z-.010,z+.010)]
                for k,(a,b) in enumerate(intervals):
                    yield (f"panel {i+1} hinge {j+1} {'end' if end else 'start'} {k+1}",
                           field,"xy",a,b,"CabinetHardware",i,True)
                if not end:
                    yield (f"panel {i+1} hinge {j+1} pin",Point(x,y).buffer(.0025,quad_segs=8),
                           "xy",z-.033,z+.033,"CabinetHardware",i,True)
    # The top hinge bracket seats on the moving panel; its bore-free
    # upper face supports the track stem without intersecting it.
    for i in range(0,n+1,2):
        link=i if i<n else i-1
        x=0. if i<n else L
        y=0. if i<n else d
        field=union_all([Point(x,y).buffer(.010,quad_segs=8),
                         box(x if i<n else x-.022,y-.008,x+.022 if i<n else x,y+.008)])
        yield (f"guide {i//2+1} panel bracket",field,"xy",h-.082,h-.078,"CabinetHardware",link,True)
    # A guide at each even axis, including the terminal guide; these
    # translate but do not turn in the continuous overhead channel.
    for i in range(0,n+1,2):
        yield (f"guide {i//2+1} stem",box(-.007,-.007,.007,.007),"xy",h-.078,h-.055,
               "CabinetHardware",i,False)
        yield (f"guide {i//2+1} carriage",box(-.016,-.019,.016,.019),"xy",h-.055,h-.017,
               "CabinetHardware",i,False)

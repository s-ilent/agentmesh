"""Dimensioned, reusable interior casework and basin schedules.

Local coordinates: X along the unit, Y towards the front, Z from the
finished floor. The back of a unit is y=0. Parts use butt joints and
disjoint material volumes, not overlapping decorative boxes.
"""
import math
from dataclasses import dataclass

@dataclass(frozen=True)
class Part:
    name:str
    role:str
    bounds:tuple

def casework(width,depth,height,*,bays=3,shelves=2,board=.022,plinth=.10,
             front="open",worktop=.035):
    if not all(math.isfinite(v) for v in (width,depth,height,board,plinth,worktop)) or not (
            .45<=width<=8 and .25<=depth<=1.10 and .50<=height<=2.8 and
            .012<=board<=.045 and .045<=plinth<=.20 and .018<=worktop<=.08):
        raise ValueError("Invalid casework dimensions")
    if not isinstance(bays,int) or not 1<=bays<=16 or not isinstance(shelves,int) or not 0<=shelves<=8 or front not in ("open","doors","drawers"):
        raise ValueError("Invalid casework layout")
    clear=(width-(bays+1)*board)/bays
    top=height-worktop
    if clear<.22 or (top-plinth-board)/(shelves+1)<.15:
        raise ValueError("Casework bays or shelf clearances too small")
    if front=="drawers" and shelves:raise ValueError("Drawer units must use shelves=0")
    parts=[]
    def part(name,role,*b):parts.append(Part(name,role,b))
    # Recessed continuous toe kick; bottom and outer sides rest on it.
    part("recessed plinth","kick",0,.04,0,width,depth-.065,plinth)
    part("bottom","carcass",0,0,plinth,width,depth,plinth+board)
    for i in range(bays+1):
        x=i*(clear+board)
        part(f"upright {i+1}","carcass",x,0,plinth+board,x+board,depth,top)
    for i in range(bays):
        x=board+i*(clear+board);X=x+clear
        part(f"back {i+1}","back",x,0,plinth+board,X,board,top)
        for j in range(shelves):
            z=plinth+board+(top-plinth-board)*(j+1)/(shelves+1)
            part(f"shelf {i+1}-{j+1}","carcass",x,board,z,X,depth-.045,z+board)
        if front=="doors":
            part(f"door {i+1}","front",x+.002,depth+.004,plinth+board+.002,X-.002,depth+.004+board,top-.002)
            z=(plinth+board+top)/2
            part(f"pull {i+1}","hardware",X-.065,depth+.004+board,z-.065,X-.052,depth+.004+board+.028,z+.065)
        elif front=="drawers":
            for j in range(3):
                lo=plinth+board+(top-plinth-board)*j/3
                hi=plinth+board+(top-plinth-board)*(j+1)/3
                part(f"drawer front {i+1}-{j+1}","front",x+.002,depth+.004,lo+.002,X-.002,depth+.004+board,hi-.002)
                part(f"drawer pull {i+1}-{j+1}","hardware",(x+X)/2-.065,depth+.004+board,hi-.065,(x+X)/2+.065,depth+.004+board+.028,hi-.052)
    part("worktop","top",-.012,-.012,top,width+.012,depth+.035,height)
    return parts

def panel_courses(width,height,pitch,*,joint=.006,thickness=.025):
    if not all(math.isfinite(v) for v in (width,height,pitch,joint,thickness)) or not (
            .25<=width<=10 and .25<=height<=3.2 and .15<=pitch<=1.5 and .001<=joint<=.02 and .01<=thickness<=.08):
        raise ValueError("Invalid panel dimensions")
    n=max(1,math.ceil(width/pitch));step=width/n
    if step<=joint+.05:raise ValueError("Panel course too narrow")
    return [Part(f"panel {i+1}","panel",(i*step+joint/2,0,0,(i+1)*step-joint/2,thickness,height)) for i in range(n)]

def basin_profile(width,depth,bowl_depth,*,rim=.035,steps=8):
    """Rounded rectangle basin section schedule with a sloping inner bowl.

    Returns concentric rounded-rectangle dimensions at each Z. The actual
    receiver triangulates the continuous shell, including the drain hole.
    """
    if not all(math.isfinite(v) for v in (width,depth,bowl_depth,rim)) or not (
            .32<=width<=.90 and .25<=depth<=.60 and .085<=bowl_depth<=.25 and
            .018<=rim<=.07 and min(width,depth)>4*rim and 4<=steps<=24):
        raise ValueError("Invalid basin profile")
    # z relative to rim; at the lowest point the opening is a drain circle.
    return [(i/steps,-bowl_depth*(1-i/steps),
             .045+(width-2*rim-.045)*(i/steps)**.65,
             .045+(depth-2*rim-.045)*(i/steps)**.65) for i in range(steps+1)]


def furniture_parts(kind,width,depth,height):
    """Independent seat/table top, legs and apron; no solid-block proxies."""
    if kind not in ("table","bench") or not all(math.isfinite(x) for x in (width,depth,height)):
        raise ValueError("Invalid furniture")
    if not .60<=width<=3.2 or not .34<=depth<=1.25 or not (
            .40<=height<=.52 if kind=="bench" else .68<=height<=.90):
        raise ValueError("Furniture dimensions outside supported range")
    top=.045 if kind=="bench" else .035
    leg=.055;inset=.065
    parts=[Part("seat" if kind=="bench" else "tabletop","top",(0,0,height-top,width,depth,height))]
    for i,x in enumerate((inset,width-inset-leg)):
        for j,y in enumerate((inset,depth-inset-leg)):
            parts.append(Part(f"leg {i+1}-{j+1}","leg",(x,y,0,x+leg,y+leg,height-top)))
    lo=height-top-.075;hi=height-top
    for i,y in enumerate((inset,depth-inset-leg)):
        parts.append(Part(f"long apron {i+1}","leg",(inset+leg,y,lo,width-inset-leg,y+leg,hi)))
    for i,x in enumerate((inset,width-inset-leg)):
        parts.append(Part(f"end apron {i+1}","leg",(x,inset+leg,lo,x+leg,depth-inset-leg,hi)))
    return parts

"""Portable metric Z-up motion for native and engine receivers.

The closed fraction is 0 (parked) to 1 (closed). Folding links alternate
between guide points on the track and off-track hinge points.
"""
import math


def folding_link(pitch, depth, angle, index):
    """Return local hinge XY and orientation for a link or terminal guide."""
    step = pitch*math.cos(angle)+depth*math.sin(angle)
    rise = pitch*math.sin(angle)-depth*math.cos(angle)
    return (index*step, rise if index % 2 else 0.,
            angle if index % 2 == 0 else -angle)


def motion_pose(meta, fraction):
    """Return world pivot position and Z rotation relative to initial pose."""
    if not 0 <= fraction <= 1:
        raise ValueError("Closed fraction must be in [0, 1]")
    pivot = meta["pivot"]
    kind = meta.get("kind", "rotate")
    if kind == "translate":
        return [x+fraction*d for x,d in zip(pivot,meta["close_delta_m"])], 0.
    if kind == "fold":
        p=meta["fold"]
        x,y,a=folding_link(p["pitch"],p["depth"],p["angle"]*(1-fraction),p["index"])
        X,Y,A=folding_link(p["pitch"],p["depth"],p["angle"],p["index"])
        u,v=p["axis"];side=p["side"]
        dx,dy=x-X,(y-Y)*side
        return [pivot[0]+u*dx-v*dy,pivot[1]+v*dx+u*dy,pivot[2]], side*(a-A) if p["rotate"] else 0.
    if kind == "path":
        keys=meta["keys"]
        for a,b in zip(keys,keys[1:]):
            if fraction<=b[0]:
                t=max(0.,min(1.,(fraction-a[0])/(b[0]-a[0])))
                values=[x+(y-x)*t for x,y in zip(a[1:],b[1:])]
                return [values[0],values[1],pivot[2]],values[2]
        return [keys[-1][1],keys[-1][2],pivot[2]],keys[-1][3]
    if kind != "rotate":
        raise ValueError("Unknown motion kind "+kind)
    return list(pivot), meta["close_delta_rad"]*fraction


def fold_driver_expressions(meta):
    """Blender-compatible simple expressions for a shared closed fraction f."""
    p=meta["fold"];i=p["index"];pitch=p["pitch"];d=p["depth"];angle=p["angle"]
    X,Y,A=folding_link(pitch,d,angle,i)
    a=f"({angle:.15g}*(1-f))"
    u,v=p["axis"];s=p["side"];x,y,_=meta["pivot"];odd=i%2
    # Combine coefficients before formatting: Blender truncates long
    # expressions, so do not repeat the full two-dimensional transform.
    def expr(base,c,k):
        return f"{base:.15g}+({c:.15g})*cos({a})+({k:.15g})*sin({a})"
    return (expr(x-u*X+v*s*Y,u*i*pitch+v*s*odd*d,u*i*d-v*s*odd*pitch),
            expr(y-v*X-u*s*Y,v*i*pitch-u*s*odd*d,v*i*d+u*s*odd*pitch),
            f"{-s*A:.15g}*f" if p["rotate"] else "0")


def path_driver_expressions(meta):
    """Piecewise linear rigid path, using Blender's simple expression subset."""
    keys=meta["keys"]
    out=[]
    for column in (1,2,3):
        terms=[f"{keys[0][column]:.15g}"]
        for a,b in zip(keys,keys[1:]):
            delta=b[column]-a[column]
            if abs(delta)>1e-12:
                terms.append(f"({delta:.15g})*min(1,max(0,(f-{a[0]:.15g})/{b[0]-a[0]:.15g}))")
        out.append("+".join(terms))
    return tuple(out)

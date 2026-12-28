"""OpenCascade variable-radius contour fillets (millimetres)."""
import math

def variable_fillet(obj,selections):
    import cadquery as cq
    from OCP.BRepFilletAPI import BRepFilletAPI_MakeFillet
    solids=obj.solids().vals()
    if len(solids)!=1 or not selections:raise ValueError("Expected one solid and fillet selections")
    shape=solids[0]
    builder=BRepFilletAPI_MakeFillet(shape.wrapped)
    for s in selections:
        r=s["radius_mm"];r=[r,r] if isinstance(r,(int,float)) else r
        if len(r)!=2 or any(not math.isfinite(x) or x<=0 for x in r):raise ValueError("Invalid fillet endpoint radii")
        edges=obj.edges(s["edges"]).vals()
        if not edges:raise ValueError("Empty fillet edge selection")
        for edge in edges:
            if builder.Contour(edge.wrapped)>0:raise ValueError("Overlapping fillet contours")
            builder.Add(float(r[0]),float(r[1]),edge.wrapped)
            if builder.Contour(edge.wrapped)<=0:raise ValueError("Could not create fillet contour")
    builder.Build()
    if not builder.IsDone():raise ValueError("OpenCascade variable fillet failed")
    result=cq.Shape.cast(builder.Shape())
    if not result.isValid() or len(result.Solids())!=1 or result.Volume()<=0:raise ValueError("Invalid variable fillet solid")
    return cq.Workplane("XY").newObject([result])

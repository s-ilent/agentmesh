"""Optional CadQuery/OpenCascade adapter. CAD dimensions are millimetres.

No CAD dependency inside Blender. Build exact solids on the host, then
export STEP and validated independent tessellations in metres for AgentMesh.
"""
from pathlib import Path
import hashlib,json,math

def build(spec):
    import cadquery as cq
    op=spec["kind"]
    if op=="box":
        w,d,h=spec["dimensions"]
        obj=cq.Workplane("XY").box(w,d,h)
    elif op=="extrude":
        obj=cq.Workplane("XY").polyline(spec["outline"]).close().extrude(spec["depth"])
    elif op=="loft":
        # Horizontal, independently dimensioned closed sections.
        sections=spec["sections"]
        obj=cq.Workplane("XY");previous=0.
        for s in sections:
            z=s["z"]
            if z<=previous and s is not sections[0]:raise ValueError("Loft section heights must increase")
            obj=obj.workplane(offset=z-previous)
            if "radius" in s:obj=obj.circle(s["radius"])
            else:obj=obj.rect(*s["size"])
            previous=z
        obj=obj.loft(ruled=bool(spec.get("ruled",False)))
    elif op=="sweep":
        # Round section along a smooth interpolating 3D CAD spline.
        import numpy as np
        path=np.asarray(spec["path"],float)
        if path.ndim!=2 or path.shape[1]!=3 or len(path)<2:raise ValueError("Expected 3D sweep path")
        tang=path[1]-path[0];tang=tang/np.linalg.norm(tang)
        ref=np.eye(3)[np.argmin(abs(tang))];xdir=np.cross(tang,ref)
        edge=cq.Edge.makeSpline([cq.Vector(*p) for p in path])
        plane=cq.Plane(origin=tuple(path[0]),xDir=tuple(xdir),normal=tuple(tang))
        obj=cq.Workplane(plane).circle(spec["radius"]).sweep(edge,transition="round")
    else:raise ValueError("Unknown CAD primitive: "+str(op))
    # Explicit operation order, named selector strings use CadQuery syntax.
    for step in spec.get("operations",[]):
        k=step["kind"]
        if k in ("fillet","chamfer"):
            selected=obj.edges(step.get("edges",""))
            if not selected.size():raise ValueError("No CAD edges selected")
            obj=getattr(selected,k)(step["radius"] if k=="fillet" else step["length"])
        elif k=="variable_fillet":
            from .cad_fillet import variable_fillet
            obj=variable_fillet(obj,step["selections"])
        elif k=="holes":
            obj=obj.faces(step.get("face",">Z")).workplane().pushPoints(step["points"]).hole(step["diameter"],depth=step.get("depth"))
        elif k=="cut":
            tool=build(step["shape"]).translate(tuple(step.get("position",[0,0,0])))
            obj=obj.cut(tool)
        else:raise ValueError("Unsupported CAD operation: "+str(k))
    shapes=obj.solids().vals()
    if len(shapes)!=1 or not shapes[0].isValid() or shapes[0].Volume()<=0:raise ValueError("Expected one valid positive-volume CAD solid")
    return obj

def tessellate(obj,*,linear_mm=.1,angular_rad=.15):
    import numpy as np,trimesh
    if not math.isfinite(linear_mm+angular_rad) or linear_mm<=0 or angular_rad<=0:raise ValueError("Invalid tessellation tolerance")
    # Clean copies: OCC caches tessellations on faces, which otherwise can
    # prevent independent high/low mesh tolerances from taking effect.
    shape=obj.solids().val().copy(mesh=False)
    v,f=shape.tessellate(linear_mm,angular_rad)
    p=np.array([x.toTuple() for x in v],float)*.001
    f=np.asarray(f,np.int64)
    mesh=trimesh.Trimesh(vertices=p,faces=f,process=False)
    mesh.merge_vertices(digits_vertex=10)
    if not mesh.is_watertight or not mesh.is_winding_consistent or mesh.volume<=0 or not mesh.nondegenerate_faces().all():
        raise ValueError("Tessellated CAD shell failed manifold/winding/area check")
    vol=shape.Volume()*1e-9
    return dict(schema=1,units="m",vertices=mesh.vertices.tolist(),faces=mesh.faces.tolist(),
        cad_volume_m3=vol,mesh_volume_m3=float(mesh.volume),triangle_count=len(mesh.faces),
        relative_volume_error=abs(float(mesh.volume)-vol)/vol,linear_mm=linear_mm,angular_rad=angular_rad)

def export(spec,out):
    import cadquery as cq
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    if any(out.iterdir()):raise ValueError("Use a fresh CAD output folder")
    obj=build(spec)
    cq.exporters.export(obj,str(out/"solid.step"))
    report={}
    for role,defaults in [("high",(.025,.08)),("low",(.25,.35))]:
        cfg=spec.get("tessellation",{}).get(role,{})
        m=tessellate(obj,linear_mm=cfg.get("linear_mm",defaults[0]),angular_rad=cfg.get("angular_rad",defaults[1]))
        path=out/(role+".json");path.write_text(json.dumps(m,separators=(",",":"),allow_nan=False))
        report[role]={k:v for k,v in m.items() if k not in ("vertices","faces")}
        report[role]["sha256"]=hashlib.sha256(path.read_bytes()).hexdigest()
    report["cadquery"]=cq.__version__
    (out/"cad-report.json").write_text(json.dumps(report,indent=2))
    return report

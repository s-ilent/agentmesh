"""Create a hollow swept elbow and lofted outlet using original build123d APIs.

All CAD dimensions in mm. Change bend radius and outlet size, retaining
the inlet, straight lengths and wall thickness. Geometry, not flow analysis.
"""
import argparse
import json
import math
from pathlib import Path
import struct
from build123d import (Circle, Edge, Plane, Wire, SweepFrame, sweep, loft,
                       section, export_step, export_gltf, import_step, Color)
p=argparse.ArgumentParser(description=__doc__)
p.add_argument("out",type=Path)
p.add_argument("--bend-radius",type=float,default=24)
p.add_argument("--refined-bend-radius",type=float,default=32)
p.add_argument("--outlet-radius",type=float,default=7)
a=p.parse_args()
a.out.mkdir(parents=True,exist_ok=False)
r=5.; wall=1.; inlet=20.; outlet=15.; taper=20.
assert min(a.bend_radius,a.refined_bend_radius)>r and a.outlet_radius>wall
assert a.refined_bend_radius!=a.bend_radius
def annulus(origin,normal,outer):
    return Plane(origin=origin,x_dir=(0,1,0),z_dir=normal)*(Circle(outer)-Circle(outer-wall))
def solid_check(s,expected):
    assert s.is_valid and len(s.solids())==1
    assert abs(s.volume-expected)/expected<1e-5,(s.volume,expected)
def check_section(shape,point,normal,outer):
    cut=section(shape,section_by=Plane(origin=point,x_dir=(0,1,0),z_dir=normal))
    fs=cut.faces()
    assert len(fs)==1 and len(fs[0].inner_wires())==1,(point,len(fs))
    expected=math.pi*(outer**2-(outer-wall)**2)
    error=abs(fs[0].area-expected)
    assert error<1e-4,(point,error)
    return {"area_mm2":fs[0].area,"expected_mm2":expected,"error_mm2":error,"holes":1}
def build(name,R):
    start=(0,0,0);p0=(inlet,0,0)
    t=math.sqrt(.5)
    mid=(inlet+R*t,0,R*(1-t))
    p1=(inlet+R,0,R)
    end=(inlet+R,0,R+outlet)
    tip=(end[0],0,end[2]+taper)
    path=Wire([Edge.make_line(start,p0),Edge.make_three_point_arc(p0,mid,p1),Edge.make_line(p1,end)])
    length=inlet+math.pi*R/2+outlet
    assert abs(path.length-length)<1e-6
    elbow=sweep(annulus(start,(1,0,0),r),path,frame=SweepFrame.CORRECTED)
    swept_volume=math.pi*(r*r-(r-wall)**2)*length
    solid_check(elbow,swept_volume)
    # Hole-aware loft: native build123d matches the single bore across sections.
    # Two circular stations give a linear conical transition.
    reducer=loft([annulus(end,(0,0,1),r),annulus(tip,(0,0,1),a.outlet_radius)],ruled=True)
    frustum=lambda r0,r1:math.pi*taper/3*(r0*r0+r0*r1+r1*r1)
    loft_volume=frustum(r,a.outlet_radius)-frustum(r-wall,a.outlet_radius-wall)
    solid_check(reducer,loft_volume)
    shape=elbow.fuse(reducer)
    expected=swept_volume+loft_volume
    solid_check(shape,expected)
    stations={"inlet":((inlet/2,0,0),(1,0,0),r),
              "bend_mid":(mid,(t,0,t),r),
              "outlet":((end[0],0,R+outlet/2),(0,0,1),r),
              "taper_mid":((end[0],0,end[2]+taper/2),(0,0,1),(r+a.outlet_radius)/2)}
    sections={key:check_section(shape,*values) for key,values in stations.items()}
    shape.color=Color(0.40,0.44,0.48)
    shape.label="Hollow elbow with tapered outlet"
    step=a.out/(name+".step");glb=a.out/(name+".glb")
    export_step(shape,step)
    assert export_gltf(shape,glb,binary=True,linear_deflection=.03,angular_deflection=.1)
    loaded=import_step(step)
    solid_check(loaded,expected)
    step_sections={key:check_section(loaded,*values) for key,values in stations.items()}
    raw=glb.read_bytes()
    assert raw[:4]==b"glTF"
    n,kind=struct.unpack_from("<I4s",raw,12)
    assert kind==b"JSON"
    doc=json.loads(raw[20:20+n])
    primitives=[p for m in doc["meshes"] for p in m["primitives"]]
    assert primitives and all({"POSITION","NORMAL"}<=set(p["attributes"]) for p in primitives)
    bbox=shape.bounding_box()
    return {"bend_radius_mm":R,"path_length_mm":path.length,"sweep_volume_mm3":elbow.volume,
            "loft_volume_mm3":reducer.volume,"volume_mm3":shape.volume,
            "expected_volume_mm3":expected,"step_volume_mm3":loaded.volume,
            "sections":sections,"step_sections":step_sections,
            "bounds_mm":[list(bbox.min),list(bbox.max)],"faces":len(shape.faces()),
            "glb_primitives":len(primitives),"glb_bytes":len(raw)}
report={"parameters":{"inlet_radius_mm":r,"wall_mm":wall,"inlet_straight_mm":inlet,
            "outlet_straight_mm":outlet,"taper_length_mm":taper,"outlet_radius_mm":a.outlet_radius},
        "initial":build("initial",a.bend_radius),"refined":build("refined",a.refined_bend_radius)}
(a.out/"report.json").write_text(json.dumps(report,indent=2)+"\n")
print(json.dumps(report,indent=2))

"""Original build123d smooth loft and Frenet-oriented noncircular spatial sweep.

CAD dimensions are millimetres. The two components demonstrate distinct
native operations rather than fusing incompatible profiles.
"""
import argparse
import json
import math
from pathlib import Path
from build123d import (Edge, Ellipse, Plane, Vector, SweepFrame, Color,
                       sweep, loft, section, export_step, export_gltf, import_step)

p=argparse.ArgumentParser(description=__doc__)
p.add_argument("out",type=Path)
p.add_argument("--outlet-width",type=float,default=22.)
p.add_argument("--helix-pitch",type=float,default=40.)
a=p.parse_args()
assert 18<=a.outlet_width<=30 and 25<=a.helix_pitch<=60
a.out.mkdir(parents=True,exist_ok=False)

def cut(shape,plane):
    faces=section(shape,section_by=plane).faces()
    assert len(faces)==1 and len(faces[0].inner_wires())==0
    face=faces[0]
    bb=plane.to_local_coords(face).bounding_box()
    return {"area_mm2":face.area,"width_mm":bb.size.X,"height_mm":bb.size.Y}

def check(s):
    assert s.is_valid and len(s.solids())==1 and s.volume>0

def write(name,shape,validate):
    check(shape)
    measurements=validate(shape)
    shape.color=Color(.38,.43,.48)
    shape.label=name
    step=a.out/(name+".step")
    export_step(shape,step)
    assert export_gltf(shape,a.out/(name+".glb"),binary=True,linear_deflection=.03,angular_deflection=.1)
    reload=import_step(step)
    check(reload)
    assert abs(reload.volume/shape.volume-1)<1e-6
    second=validate(reload)
    bb=shape.bounding_box()
    return {"volume_mm3":shape.volume,"step_volume_mm3":reload.volume,
            "faces":len(shape.faces()),"bounds_mm":[list(bb.min),list(bb.max)],
            "measurements":measurements,"step_measurements":second}

# Smooth non-ruled multi-station transition with independently editable
# width and height. Use aligned ellipses to avoid ambiguous wire seams.
stations=[(0,8.,5.),(12,8.5,5.5),(24,10.,6.),(36,a.outlet_width/2-.25,6.5),(48,a.outlet_width/2,7.)]
profiles=[Plane.XY.offset(z)*Ellipse(x,y) for z,x,y in stations]
smooth=loft(profiles,ruled=False)
def validate_loft(shape):
    rows=[]
    for z,x,y in stations[1:-1]:
        m=cut(shape,Plane.XY.offset(z))
        assert abs(m["area_mm2"]/(math.pi*x*y)-1)<.001,(z,m)
        assert abs(m["width_mm"]-2*x)<.02 and abs(m["height_mm"]-2*y)<.02
        rows.append({"z_mm":z,**m})
    # Sample slope on either side of each interior station, rather than
    # assuming that non-ruled automatically certifies tangent continuity.
    slopes=[]
    for z,_,_ in stations[1:-1]:
        d=.05
        lo,mid,hi=[cut(shape,Plane.XY.offset(q)) for q in (z-d,z,z+d)]
        jump={k:abs((hi[k]-mid[k])/d-(mid[k]-lo[k])/d) for k in ("width_mm","height_mm")}
        assert max(jump.values())<.03,(z,jump)
        slopes.append({"z_mm":z,"finite_difference_slope_jump":jump})
    return {"interior_stations":rows,"slope_checks":slopes}

# A half-turn spatial helix with a radially oriented elliptical section.
# Frenet frame keeps the major axis radial as the helix climbs.
radius=25.
path=Edge.make_helix(a.helix_pitch,a.helix_pitch/2,radius)
def frame(t):
    pos=path.position_at(t)
    tangent=path.tangent_at(t)
    radial=Vector(pos.X,pos.Y,0).normalized()
    return Plane(origin=pos,x_dir=radial,z_dir=tangent)
swept=sweep(frame(0)*Ellipse(3.,1.5),path,frame=SweepFrame.FRENET)
expected_volume=math.pi*3*1.5*path.length
def validate_sweep(shape):
    assert abs(shape.volume/expected_volume-1)<.001
    rows=[]
    for t in (.15,.35,.55,.75,.85):
        m=cut(shape,frame(t))
        assert abs(m["area_mm2"]/(math.pi*3*1.5)-1)<.002,(t,m)
        assert abs(m["width_mm"]-6)<.03 and abs(m["height_mm"]-3)<.03,(t,m)
        rows.append({"path_fraction":t,**m})
    return {"expected_volume_mm3":expected_volume,"path_length_mm":path.length,"radial_sections":rows}

report={"stations":stations,"helix_pitch_mm":a.helix_pitch,"loft":write("loft",smooth,validate_loft),
        "sweep":write("sweep",swept,validate_sweep)}
(a.out/"report.json").write_text(json.dumps(report,indent=2)+"\n")
print(json.dumps(report,indent=2))

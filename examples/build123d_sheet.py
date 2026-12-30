"""Fold, hem and unfold a perforated sheet-metal enclosure using build123d.

Based on the upstream sheet metal enclosure tutorial by Gumyr (Apache-2.0):
https://github.com/build123d/build123d/blob/a57e0e9de57b6760ffa71b47b57fbf4bb48a6002/docs/tutorials/sheet_metal_enclosure.py
Uses original operations, with two neutral-axis settings and independent
solid/flat-pattern checks. Dimensions in mm; no manufacturing certification.
"""
import argparse
import json
import math
from pathlib import Path
from build123d import (Align, Axis, Box, Circle, Color, Convexity, ExportDXF,
    ExportSVG, GridLocations, HemType, LineType, Pos, Rectangle, ReliefType,
    SheetMetalParameters, Shell, Unit, corner_relief, export_gltf, export_step,
    flange, hem, import_step, thicken, unfold)

p=argparse.ArgumentParser(description=__doc__)
p.add_argument("out",type=Path)
p.add_argument("--length",type=float,default=120)
p.add_argument("--width",type=float,default=80)
p.add_argument("--wall-height",type=float,default=25)
a=p.parse_args()
assert a.length>=80 and a.width>=60 and a.wall_height>=25
a.out.mkdir(parents=True,exist_ok=False)
t=1.5
def build(k):
    params=SheetMetalParameters(thickness=t,bend_radius=2,k_factor=k)
    sheet=Shell(Rectangle(a.length,a.width))
    sheet=flange(sheet.rims(),length=a.wall_height,gaps=3.5,sheet_parameters=params)
    base=sheet.flats().sort_by(Axis.Z)[0]
    corners=base.vertices().filter_by(Convexity.CONVEX)
    sheet=corner_relief(corners,ReliefType.ROUND,radius=3,sheet_parameters=params)
    sheet-=GridLocations(a.length-30,a.width-30,2,2)*Circle(2)
    sheet-=Pos(0,a.width/2)*Box(20,8,20)
    long_rims=sheet.rims().filter_by(Axis.X).group_by(Axis.Z)[-1]
    assert len(long_rims)==2
    sheet=hem(long_rims,HemType.OPEN,width=6,opening=1.5,sheet_parameters=params)
    assert sheet.is_valid
    return sheet,params
def make(name,k):
    sheet,params=build(k)
    part=thicken(sheet,sheet_parameters=params)
    assert part.is_valid and len(part.solids())==1 and part.volume>0
    flat,mapping=unfold(sheet,params,align=Align.MIN)
    assert flat.is_valid and flat.bounding_box().size.Z<1e-6
    records=[]
    faces=list(flat.faces())
    cut_edges=[edge for edge in flat.edges()
               if sum(any(edge.is_same(e) for e in f.edges()) for f in faces)==1]
    assert cut_edges
    for face in faces:
        record=mapping[face]
        if record.is_bend:
            expected=record.inside_radius+k*t
            assert abs(record.neutral_radius-expected)<1e-6
            records.append({"angle_deg":record.angle,"inside_radius_mm":record.inside_radius,
                 "neutral_radius_mm":record.neutral_radius,
                 "allowance_mm":math.radians(abs(record.angle))*record.neutral_radius,
                 "up":record.up,"line_length_mm":record.bend_line.length})
    assert len(records)>=6
    # Export only free boundary edges as cut lines, not internal face seams.
    dx=ExportDXF(unit=Unit.MM)
    dx.add_layer("cut")
    dx.add_layer("bend_up",line_type=LineType.DASHED)
    dx.add_layer("bend_down",line_type=LineType.DASHED)
    dx.add_shape(cut_edges,layer="cut")
    for face in faces:
        r=mapping[face]
        if r.is_bend:dx.add_shape(r.bend_line,layer="bend_up" if r.up else "bend_down")
    dx.write(a.out/(name+".dxf"))
    svg=ExportSVG(scale=1,margin=4)
    svg.add_layer("cut",line_weight=.25)
    svg.add_layer("bends",line_type=LineType.DASHED,line_weight=.2)
    svg.add_shape(cut_edges,layer="cut")
    svg.add_shape([mapping[f].bend_line for f in faces if mapping[f].is_bend],layer="bends")
    svg.write(a.out/(name+".svg"))
    # Independent neutral-axis relation: geometric volume equals mid-surface
    # development area times thickness (for K=.5).
    if k==.5:assert abs(part.volume/(flat.area*t)-1)<1e-5
    part.color=Color(.45,.49,.52)
    part.label="Hemmed enclosure"
    step=a.out/(name+".step")
    export_step(part,step)
    assert export_gltf(part,a.out/(name+".glb"),binary=True,linear_deflection=.08,angular_deflection=.16)
    reload=import_step(step)
    assert reload.is_valid and len(reload.solids())==1 and abs(reload.volume/part.volume-1)<1e-6
    bb=part.bounding_box()
    return {"k_factor":k,"volume_mm3":part.volume,"step_volume_mm3":reload.volume,
         "bounds_mm":[list(bb.min),list(bb.max)],"faces":len(part.faces()),
         "flat_area_mm2":flat.area,"flat_bounds_mm":list(flat.bounding_box().size),
         "flat_faces":len(faces),"cut_edges":len(cut_edges),"bends":records}
mid=make("initial",.5)
refined=make("refined",.33)
assert abs(mid["volume_mm3"]/refined["volume_mm3"]-1)<1e-6
assert refined["flat_area_mm2"]<mid["flat_area_mm2"]
assert len(mid["bends"])==len(refined["bends"])
report={"thickness_mm":t,"initial":mid,"refined":refined}
(a.out/"report.json").write_text(json.dumps(report,indent=2)+"\n")
print(json.dumps(report,indent=2))

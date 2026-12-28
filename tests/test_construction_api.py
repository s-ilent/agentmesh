"""Blender-side primitive and manifest tests, independent of baking."""

# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import sys,json,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bpy
from agentmesh import primitives
from agentmesh.core import diagnostics
from agentmesh.manifest import resolve
bpy.ops.wm.read_factory_settings(use_empty=True)
parts={}
for name,shape in [
    ("drilled_plate",{"kind":"box","dimensions":[.12,.06,.01],"cuts":[{"shape":{"kind":"cylinder","radius":.01,"depth":.03,"low_segments":32},"position":[.02,0,0]}]}),
    ("hollow_ring",{"kind":"lathe","profile":[[.01,-.005],[.025,-.005],[.025,.005],[.01,.005]],"low_segments":24}),
    ("aperture",{"kind":"rectangular_tube","width":.9,"height":1.2,"depth":.08,"wall":.065}),
    ("concave_profile",{"kind":"extrude","outline":[[0,0],[.1,0],[.1,.04],[.04,.04],[.04,.12],[0,.12]],"depth":.015}),
]:
    ob=primitives.build(name,shape);d=diagnostics(ob)
    assert d["nonmanifold_edges"]==0 and d["degenerate_faces"]==0 and d["volume_m3"]>0
    parts[name]=d
# Actual aperture volumes checked against analytic polygon volumes.
expect=.12*.06*.01-32*.01**2*math.sin(2*math.pi/32)/2*.01
assert abs(parts["drilled_plate"]["volume_m3"]-expect)<1e-9
expect=(.9*1.2-(.9-.13)*(1.2-.13))*.08
assert abs(parts["aperture"]["volume_m3"]-expect)<1e-8
spec=json.loads((_ROOT/"examples/service-opening.json").read_text())
r=resolve(spec,{"width":1000});assert len(r["parts"])==5 and r["expected_dimensions"][0]==1000
negative=[]
for name,fn in [
    ("invalid_override",lambda:resolve(spec,{"width":1})),
    ("unsafe_expression",lambda:resolve(spec,{"width":"=__import__('os')"})),
    ("self_intersecting_profile",lambda:primitives.extrude("bad",[(0,0),(.1,.1),(0,.1),(.1,0)],.01)),
    ("closed_aperture",lambda:primitives.rectangular_tube("bad",.1,.2,.01,.06))
]:
    try:fn()
    except ValueError as e:negative.append({"test":name,"error":str(e)})
    else:raise AssertionError(name)
print("RESULT",json.dumps({"solids":parts,"negative_controls":negative,"parameter_override":True}))

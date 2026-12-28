import sys,json,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import bpy
from agentmesh.primitives import rectangular_tube,box
bpy.ops.wm.read_factory_settings(use_empty=True)
a=sys.argv[sys.argv.index("--")+1:];out=Path(a[0]);out.mkdir(exist_ok=True)
frame=rectangular_tube("frame",.12,.08,.004,.012)
bad=box("filled",(.12,.08,.004))
oc=box("occluder",(.025,.10,.003));oc.location=(.025,0,.01)
bpy.context.view_layer.update()
bpy.ops.wm.save_as_mainfile(filepath=str(out/"fixture.blend"))

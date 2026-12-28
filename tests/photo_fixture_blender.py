import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import bpy
from agentmesh.primitives import box
bpy.ops.wm.read_factory_settings(use_empty=True)
body=box("body",(.12,.08,.055))
top=box("raised",(.032,.035,.023));top.location=(-.027,0,.039)
bpy.context.view_layer.update()
out=Path(sys.argv[sys.argv.index("--")+1]);bpy.ops.wm.save_as_mainfile(filepath=str(out))

import bpy,sys
from pathlib import Path
a=sys.argv[sys.argv.index("--")+1:]
ob=bpy.data.objects["raised"];ob.location.x+=.008
bpy.context.view_layer.update()
bpy.ops.wm.save_as_mainfile(filepath=str(Path(a[0]).resolve()))

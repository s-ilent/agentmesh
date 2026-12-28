"""Four material, eight-triangle real bake/export qualification fixture."""

# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bpy
from agentmesh.core import mat
from agentmesh.materials import material
from agentmesh.atlas_pipeline import stage,attach,export_glb
out=Path(sys.argv[sys.argv.index("--")+1]).resolve();out.mkdir(parents=True,exist_ok=True)
bpy.ops.object.select_all(action="SELECT");bpy.ops.object.delete(use_global=False)
sc=bpy.context.scene;sc.render.threads_mode="FIXED";sc.render.threads=4
def panels(name,z,materials):
    verts=[];faces=[]
    for i in range(4):
        x=i*.05; j=len(verts)
        verts.extend([(x,0,z),(x+.04,0,z),(x+.04,.03,z),(x,.03,z)])
        faces.extend([(j,j+1,j+2),(j,j+2,j+3)])
    me=bpy.data.meshes.new(name);me.from_pydata(verts,[],faces);me.update()
    ob=bpy.data.objects.new(name,me);sc.collection.objects.link(ob)
    for m in materials:me.materials.append(m)
    for layername,offset in [("UV0",16),("UV1",8)]:
        layer=me.uv_layers.new(name=layername)
        for poly in me.polygons:
            i=poly.index//2;x=16+(i%2)*128;y=16+(i//2)*128
            if offset==8:x-=8;y-=8
            coords=[(x,y),(x+96,y),(x+96,y+72),(x,y+72)]
            for l in poly.loop_indices:
                k=me.loops[l].vertex_index%4
                layer.data[l].uv=(coords[k][0]/256,coords[k][1]/256)
            poly.material_index=i if len(materials)>1 else 0
    me.uv_layers.active=me.uv_layers["UV0"];me.uv_layers["UV0"].active_render=True
    return ob
shared=mat("Shared constant",(.18,.2,.22))
high=panels("HP",.00015,[shared,shared,mat("Other A",(.6,.3,.1)),mat("Other B",(.05,.08,.12))])
low=panels("LP",0,[mat("Target",(.5,.5,.5))])
stage(low,high,out/"raw",size=256,extrusion=.001,ray=.002)
bpy.ops.wm.save_as_mainfile(filepath=str(out/"stage.blend"))

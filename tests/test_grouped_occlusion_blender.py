"""Direct grouped AO and generated-image persistence, outside any project."""
import sys, json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import bpy,numpy as np
from agentmesh.occlusion import bake_grouped_ao,persist_generated_image
from agentmesh.core import mat
out=Path(sys.argv[sys.argv.index("--")+1]);out.mkdir(parents=True,exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
high={};low={}
for i,name in enumerate(("base","upper")):
    for role,group in (("HP",high),("LP",low)):
        bpy.ops.mesh.primitive_cube_add(size=.02,location=(0,0,i*.023))
        o=bpy.context.object;o.name=role+" "+name;group[name]=o
        o.data.materials.append(mat(role+" "+name,(.5,.5,.5)))
        if role=="LP":
            uv=o.data.uv_layers.active;uv.name="UV0"
            # Each cube's original UV net occupies its own atlas half.
            for loop in uv.data:loop.uv.x=loop.uv.x*.45+.025+i*.5
before={o.name:(o.hide_render,o.hide_get(),o.data.materials[0].name) for o in [*high.values(),*low.values()]}
args=dict(size=128,distance_m=.012,extrusion=.0005,ray=.002,samples=64)
iso=bake_grouped_ao(high,low,[["base"],["upper"]],out/"isolated.png",**args)
rigid=bake_grouped_ao(high,low,[["base","upper"]],out/"rigid.png",**args)
hits=iso[...,1]>.5
assert np.array_equal(hits,rigid[...,1]>.5) and hits.any()
assert np.any(rigid[...,0][hits]<iso[...,0][hits]-.05)
assert before=={o.name:(o.hide_render,o.hide_get(),o.data.materials[0].name) for o in [*high.values(),*low.values()]}
im=bpy.data.images.new("Edited image",8,8,alpha=True)
im.colorspace_settings.name="Non-Color"
values=np.tile(np.array([.25,.5,1.,1.],np.float32),64)
im.pixels.foreach_set(values);persist_generated_image(im)
node=low["base"].data.materials[0].node_tree.nodes.new("ShaderNodeTexImage");node.image=im
bpy.ops.wm.save_as_mainfile(filepath=str(out/"reopen.blend"))
bpy.ops.wm.open_mainfile(filepath=str(out/"reopen.blend"))
im=bpy.data.images["Edited image"];actual=np.empty(256,np.float32);im.pixels.foreach_get(actual)
assert im.packed_file and np.max(np.abs(actual-values))<=1/255+.00001
report=dict(hit_count=int(hits.sum()),rigid_darker_count=int((rigid[...,0][hits]<iso[...,0][hits]-.05).sum()),
            restored_materials_visibility=True,generated_pixels_survived=True)
(out/"report.json").write_text(json.dumps(report,indent=2))
print(report,flush=True)

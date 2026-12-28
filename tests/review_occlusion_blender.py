"""Review actual exported standalone panel, with separate AO diagnostic."""
import sys
from pathlib import Path
import bpy
from mathutils import Vector
out=Path(sys.argv[sys.argv.index("--")+1])
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(out/"runtime.glb"))
sc=bpy.context.scene
mesh=next(o for o in sc.objects if o.type=="MESH")
tree=mesh.data.materials[0].node_tree
ao=next(n for n in tree.nodes if n.type=="GROUP" and n.inputs.get("Occlusion") and n.inputs["Occlusion"].is_linked)
red=ao.inputs["Occlusion"].links[0].from_socket
sc.world=bpy.data.worlds.new("Studio");sc.world.use_nodes=True
bg=sc.world.node_tree.nodes.get("Background");bg.inputs[0].default_value=(.35,.35,.35,1);bg.inputs[1].default_value=.6
sc.render.engine="CYCLES";sc.cycles.samples=24;sc.cycles.use_denoising=True
def aim(o,pt):o.rotation_euler=(Vector(pt)-o.location).to_track_quat("-Z","Y").to_euler()
for pos,power in [((-.2,-.25,.35),8),((.2,.1,.25),5)]:
    bpy.ops.object.light_add(type="AREA",location=pos)
    o=bpy.context.object;o.data.energy=power;o.data.size=.18;aim(o,(0,0,0))
bpy.ops.object.camera_add(location=(.13,-.19,.29));cam=bpy.context.object;sc.camera=cam;cam.data.type="ORTHO";cam.data.ortho_scale=.22;aim(cam,(0,0,0))
sc.render.resolution_x=720;sc.render.resolution_y=520;sc.render.resolution_percentage=100
sc.render.filepath=str(out/"review_beauty.png");bpy.ops.render.render(write_still=True)
em=tree.nodes.new("ShaderNodeEmission");tree.links.new(red,em.inputs[0])
surface=next(n for n in tree.nodes if n.type=="OUTPUT_MATERIAL" and n.is_active_output);tree.links.new(em.outputs[0],surface.inputs["Surface"])
sc.view_settings.view_transform="Standard";sc.view_settings.look="None"
sc.render.filepath=str(out/"review_ao.png");bpy.ops.render.render(write_still=True)

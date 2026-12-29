"""Optional Blender studio review of the actual GLB exports (Cycles CPU).
Run with blender -b -t 4 --python studio.py -- /path/to/results [full|detail].
"""
import bpy, math, sys
from pathlib import Path
from mathutils import Vector
from math import sin,cos,radians
root=Path(sys.argv[sys.argv.index('--')+1]).resolve()
mode=sys.argv[sys.argv.index('--')+2] if len(sys.argv)>sys.argv.index('--')+2 else 'full'
# Detail framing is for seed 91; full shots are also seed 91.
views={'fern':(110,40),'orchid':(-90,10),'succulent':(110,40),'climber':(160,13)}
close={'fern':((.19,.25,.02),.49,110,65),'orchid':((-.12,.49,.14),.23,-90,8),'succulent':((0,.09,0),.55,110,76),'climber':((-.31,.752,-.112),.17,-135,19)}
def to_bl(p):return Vector((p[0],-p[2],p[1]))
def aim(obj,point):obj.rotation_euler=(point-obj.location).to_track_quat('-Z','Y').to_euler()
for name,(az,el) in views.items():
 bpy.ops.wm.read_factory_settings(use_empty=True)
 bpy.ops.import_scene.gltf(filepath=str(root/f'{name}_91'/'plant.glb'))
 meshes=[o for o in bpy.context.scene.objects if o.type=='MESH']
 points=[o.matrix_world@Vector(p) for o in meshes for p in o.bound_box]
 lo=Vector(tuple(min(p[i] for p in points) for i in range(3)));hi=Vector(tuple(max(p[i] for p in points) for i in range(3)))
 extent=max(hi-lo);center=(hi+lo)*.5
 if mode=='detail':
  pt,ortho,az,el=close[name];target=to_bl(pt)
 else:
  target=center;ortho=extent*(1.42 if name=='orchid' else 1.23)
 a,e=radians(az),radians(el);direction=to_bl((sin(a)*cos(e),sin(e),cos(a)*cos(e)))
 bpy.ops.object.camera_add(location=target+direction*extent*3);cam=bpy.context.object;aim(cam,target);cam.data.type='ORTHO';cam.data.ortho_scale=ortho;cam.data.clip_start=.001;cam.data.clip_end=extent*20
 scene=bpy.context.scene;scene.camera=cam
 scene.world=bpy.data.worlds.new('Studio world');scene.world.use_nodes=True;bg=scene.world.node_tree.nodes.get('Background');bg.inputs['Color'].default_value=(.24,.28,.34,1);bg.inputs['Strength'].default_value=.65
 for label,pos,power,size in [('Key',(-1.8,-2.0,3.0),200,2.1),('Fill',(2,-.4,1.5),90,2.3),('Rim',(0,2,2.6),150,1.8)]:
  bpy.ops.object.light_add(type='AREA',location=center+Vector(pos)*extent);light=bpy.context.object;light.name=label;light.data.energy=power*extent**2;light.data.shape='DISK';light.data.size=size*extent;aim(light,center)
 scene.render.engine='CYCLES';scene.cycles.samples=12;scene.cycles.use_denoising=True;scene.cycles.max_bounces=4
 scene.render.resolution_x=scene.render.resolution_y=480;scene.render.resolution_percentage=100
 scene.view_settings.view_transform='AgX';scene.render.image_settings.file_format='PNG';scene.render.film_transparent=True
 scene.render.filepath=str(root/f'{name}_{mode}.png');bpy.ops.render.render(write_still=True)

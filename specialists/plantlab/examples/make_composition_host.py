"""Recreate the simple test window wall. Y-up, metres. No external assets."""
from pathlib import Path
import trimesh
scene=trimesh.Scene()
for name,lo,hi,color in [
 ('left_pier',[-2,0,-.1],[-.84,2.8,.1],[201,191,173,255]),
 ('right_pier',[.84,0,-.1],[2,2.8,.1],[201,191,173,255]),
 ('header',[-.84,2.26,-.1],[.84,2.8,.1],[201,191,173,255]),
 ('sill_wall',[-.84,0,-.1],[.84,.68,.1],[201,191,173,255]),
 ('ledge',[-2.1,2.72,-.155],[2.1,2.88,.395],[153,143,125,255]),
 ('window_sill',[-.95,.63,-.07],[.95,.73,.35],[153,143,125,255]),
]:
 import numpy as np
 lo,hi=np.array(lo),np.array(hi)
 mesh=trimesh.creation.box(hi-lo);mesh.apply_translation((lo+hi)/2);mesh.visual.face_colors=color
 scene.add_geometry(mesh,node_name=name,geom_name=name)
scene.export(Path(__file__).with_name('arch.glb'))

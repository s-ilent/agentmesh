"""Run: blender -b -P blender_reference.py -- input.fbx output.glb
Optional Blender-only FBX conversion; preserve scene transform and texture alpha where connected.
"""
import bpy,sys
from pathlib import Path
src,dst=map(Path,sys.argv[sys.argv.index("--")+1:])
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(src.resolve()))
bpy.ops.export_scene.gltf(filepath=str(dst.resolve()),export_format="GLB")

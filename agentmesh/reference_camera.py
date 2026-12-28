"""Materialize a calibrated pinhole camera in Blender 4.5.

No host SciPy/OpenCV dependency inside Blender. Conventions match multiview:
image coordinates are continuous pixels from the upper-left image boundary.
"""
import bpy,numpy as np
from mathutils import Matrix,Vector
from bpy_extras.object_utils import world_to_camera_view

def create(camera,*,name="Reference",scene=None,activate=True):
    scene=bpy.context.scene if scene is None else scene
    k=np.asarray(camera["K"],float);r=np.asarray(camera["R"],float);t=np.asarray(camera["t_m"],float)
    w,h=camera["image_size"]
    if k.shape!=(3,3) or r.shape!=(3,3) or t.shape!=(3,) or not np.isfinite(np.r_[k.ravel(),r.ravel(),t]).all() or min(k[0,0],k[1,1],w,h)<=0:
        raise ValueError("Invalid calibrated camera")
    if not np.allclose(k,[[k[0,0],0,k[0,2]],[0,k[1,1],k[1,2]],[0,0,1]],atol=1e-10,rtol=0) or not np.allclose(r.T@r,np.eye(3),atol=1e-8,rtol=0) or abs(np.linalg.det(r)-1)>1e-8:raise ValueError("Invalid pinhole pose")
    data=bpy.data.cameras.new(name);ob=bpy.data.objects.new(name,data);scene.collection.objects.link(ob)
    data.type="PERSP";data.sensor_fit="HORIZONTAL";data.sensor_width=36.
    data.lens=k[0,0]/w*data.sensor_width
    ratio=k[0,0]/k[1,1]
    data.shift_x=(w/2-k[0,2])/w
    data.shift_y=(k[1,2]-h/2)*ratio/w
    m=np.eye(4);m[:3,:3]=r.T@np.diag([1,-1,-1]);m[:3,3]=-r.T@t
    ob.matrix_world=Matrix(m.tolist())
    if activate:
        scene.camera=ob;scene.render.resolution_x=w;scene.render.resolution_y=h;scene.render.resolution_percentage=100
        scene.render.pixel_aspect_x=max(1.,1/ratio);scene.render.pixel_aspect_y=max(1.,ratio)
        bpy.context.view_layer.update()
    return ob

def pixel_projection(scene,camera,points):
    w,h=scene.render.resolution_x,scene.render.resolution_y
    result=[]
    for p in points:
        q=world_to_camera_view(scene,camera,Vector(p))
        if q.z<=0:raise ValueError("Landmark behind Blender camera")
        result.append([q.x*w,(1-q.y)*h])
    return np.asarray(result)

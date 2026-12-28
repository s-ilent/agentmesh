import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import bpy,numpy as np
from mathutils import Vector
from agentmesh.primitives import box
from agentmesh.core import mat
from agentmesh.recess_detail import recess_face,rounded_rectangle,circle,face_frame,rounded_lip
from agentmesh.mesh_inspect import evaluated,bvh
bpy.ops.wm.read_factory_settings(use_empty=True)
o=box("existing cabinet",(.16,.10,.020));o.location=(.03,-.02,.01)
o.data.materials.append(mat("paint",(.4,.15,.1)));o.data.materials.append(mat("machined seat",(.4,.4,.4)));o.data.materials.append(mat("recess floor",(.1,.1,.1)))
for f in o.data.polygons:f.material_index=f.index%2
bpy.context.view_layer.update()
face=next(f.index for f in o.data.polygons if f.normal.z>.99)
orig=[tuple(v.co) for v in o.data.vertices];original_faces=[tuple(f.vertices) for f in o.data.polygons];original_materials=[f.material_index for f in o.data.polygons]
def specification(seg):
    panel=dict(outline=rounded_rectangle(.09,.055,.005,center=(-.015,0),quarter_segments=seg),stages=[dict(offset_m=.001,depth_m=.001,material_index=1),dict(offset_m=.001,depth_m=.003),dict(offset_m=.003,depth_m=.003,material_index=1),dict(offset_m=.003,depth_m=.005)],floor_material_index=2)
    sockets=[]
    for y in [-.025,.025]:
        sockets.append(dict(outline=circle(.006,center=(.056,y),segments=seg*4),stages=[dict(offset_m=.0005,depth_m=.0005,material_index=1,smooth=True),dict(offset_m=.0005,depth_m=.002,material_index=1,smooth=True),dict(offset_m=.003,depth_m=.002,material_index=1),dict(offset_m=.003,depth_m=.008,smooth=True)],floor_material_index=2))
    return [panel,*sockets]
rows={}
for name,seg in [("low",4),("high",16)]:
    q,r=recess_face(o,face,specification(seg),min_ligament_m=.003,min_floor_m=.003)
    assert orig==[tuple(v.co) for v in o.data.vertices] and original_faces==[tuple(f.vertices) for f in o.data.polygons] and original_materials==[f.material_index for f in o.data.polygons]
    assert orig==[tuple(v.co) for v in q.data.vertices[:len(orig)]]
    keep=[i for i in range(len(original_faces)) if i!=face]
    assert [tuple(f.vertices) for f in q.data.polygons[:len(keep)]]==[original_faces[i] for i in keep]
    assert [f.material_index for f in q.data.polygons[:len(keep)]]==[original_materials[i] for i in keep]
    assert list(q.data.materials)==list(o.data.materials)
    p,f=evaluated(q);tree=bvh(p,f)
    depths={}
    for label,x,y,expected in [("panel_floor",-.015,0,.005),("panel_shelf",.028,0,.003),("seat",.056+.004,-.025,.002),("pilot_floor",.056,-.025,.008),("untouched_surface",-.07,0,0)]:
        start=Vector((x+o.location.x,y+o.location.y,.025+o.location.z));hit,_,_,dist=tree.ray_cast(start,Vector((0,0,-1)))
        assert hit is not None
        depth=dist-.015
        assert abs(depth-expected)<3e-6,(name,label,depth,expected)
        depths[label]=depth
    assert r["min_sampled_floor_m"]>.01199
    rows[name]=dict(**r,ray_measured_depths_m=depths)
assert rows["high"]["after"]["triangles"]>rows["low"]["after"]["triangles"]
neg=[]
def reject(name,pockets,**kw):
    before=len(bpy.data.objects)
    try:recess_face(o,face,pockets,**kw)
    except ValueError as e:neg.append(dict(test=name,reason=str(e)));assert len(bpy.data.objects)==before
    else:raise AssertionError(name)
base=specification(4)
reject("overlapping pockets",[base[0],base[0]])
reject("outer ligament",[dict(outline=circle(.01,center=(.078,0)),stages=[dict(offset_m=0,depth_m=.002)])])
reject("thin backing",[dict(outline=circle(.01),stages=[dict(offset_m=0,depth_m=.019)])],min_floor_m=.003)
reject("collapsed offset",[dict(outline=circle(.01),stages=[dict(offset_m=.02,depth_m=.002)])])
reject("undercut stage",[dict(outline=circle(.01),stages=[dict(offset_m=.002,depth_m=.002),dict(offset_m=.001,depth_m=.003)])])
# Rounded lip: verify actual section vertices at each quarter-circle
# sample on a rectangular mouth, followed by a vertical wall.
rad=.002;st=rounded_lip(rad,segments=12,material_index=1)
q,r=recess_face(o,face,[dict(outline=rounded_rectangle(.06,.04),stages=st+[dict(offset_m=rad,depth_m=.006)])])
p=np.array([tuple(v.co) for v in q.data.vertices]);errors=[]
for step in st:
    off,dep=step["offset_m"],step["depth_m"]
    target=np.array([.03-off,.02-off,.01-dep]);errors.append(float(np.linalg.norm(p-target,axis=1).min()))
    assert abs(off**2+(dep-rad)**2-rad**2)<1e-15
assert max(errors)<2e-7
print("RESULT",json.dumps(dict(variants=rows,rounded_lip=dict(radius_m=rad,segments=len(st),max_vertex_error_m=max(errors),triangles=r["after"]["triangles"]),negative_controls=neg,source_preserved=True)))

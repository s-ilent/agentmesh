"""Native Blender tests for wrapped seams on existing housings."""
import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import bpy,numpy as np
from mathutils import Vector
from agentmesh.primitives import solid
from agentmesh.core import mat
from agentmesh.recess_detail import rounded_rectangle
from agentmesh.belt_detail import refine_belt,seam_profile,trace_belt,rounded_seam_profile
from agentmesh.mesh_inspect import evaluated,bvh
bpy.ops.wm.read_factory_settings(use_empty=True)

def fixture(name,outline):
    n=len(outline);levels=[-.02,-.008,.008,.02]
    pts=[(*p,z) for z in levels for p in outline]
    faces=[list(reversed(range(n))),list(range(3*n,4*n))]
    for k in range(3):
        for i in range(n):
            j=(i+1)%n;faces.append([k*n+i,k*n+j,(k+1)*n+j,(k+1)*n+i])
    ob=solid(name,pts,faces);ob.data.materials.append(mat(name+' body',(.36,.17,.1)));ob.data.materials.append(mat(name+' dark seam',(.04,.04,.04)))
    for f in ob.data.polygons:f.use_smooth=len(f.vertices)==4 and abs(f.normal.z)<.1
    for f in ob.data.polygons:f.material_index=0
    ob.location=(.03,.01,.025);ob.rotation_euler=(.23,-.17,.38);bpy.context.view_layer.update()
    return ob,list(range(n,2*n)),list(range(2*n,3*n))

def snap(o):
    return ([tuple(v.co) for v in o.data.vertices],[(tuple(f.vertices),f.material_index,f.use_smooth) for f in o.data.polygons])

def check(name,outline,depth,bevel):
    ob,a,b=fixture(name,outline);orig=snap(ob);n=len(a)
    faces=[f.index for f in ob.data.polygons if set(f.vertices)<=set(a+b)]
    ta,tb=trace_belt(ob,faces);assert set(ta)==set(a) and set(tb)==set(b)
    assert set(trace_belt(ob,faces,direction=(0,0,-1))[0])==set(b)
    q,r=refine_belt(ob,ta,tb,seam_profile(.006,depth,belt_width_m=.016,bevel_m=bevel,floor_material_index=1),max_offset_m=.004)
    assert snap(ob)==orig
    assert snap(q)[0][:len(orig[0])]==orig[0]
    selected=[f for f in orig[1] if set(f[0])<=set(a+b)]
    assert len(selected)==n
    keep=[f for f in orig[1] if f not in selected]
    assert snap(q)[1][:len(keep)]==keep
    assert list(q.data.materials)==list(ob.data.materials)
    # Ray-test the actual world-space seam floor at the midpoint of each
    # supporting original face. The 5 mm starting distance is outside both
    # groove and ridge. Also probe original shoulders at +/- 6 mm.
    p,f=evaluated(q);tree=bvh(p,f);M=ob.matrix_world;R=M.to_3x3()
    errors=[];shoulder=[]
    for i in range(n):
        aa=np.array(outline[i]);bb=np.array(outline[(i+1)%n]);e=bb-aa;normal=np.array([e[1],-e[0],0.]);normal/=np.linalg.norm(normal)
        xy=(aa+bb)/2
        for z,target,arr in [(0,depth,errors),(-.006,0,shoulder),(.006,0,shoulder)]:
            loc=Vector((*xy,z));nn=Vector(normal);hit,_,_,d=tree.ray_cast(M@(loc+.005*nn),-(R@nn))
            assert hit is not None,(name,i,z)
            arr.append(abs(d-.005-target))
    assert max(errors+shoulder)<3e-6,(name,max(errors),max(shoulder))
    assert sum(f.material_index==1 for f in q.data.polygons)==n
    assert abs(r['max_actual_offset_error_m'])<1e-6
    assert np.sign(r['volume_delta_m3'])==-np.sign(depth)
    r.update(ray_floor_max_error_m=max(errors),ray_shoulder_max_error_m=max(shoulder),ray_samples=len(errors+shoulder),floor_material_faces=n)
    return ob,a,b,r

results={}
for name,outline,depth,bevel in [
    ('square',rounded_rectangle(.12,.08),.0015,0.),
    ('rounded_low',rounded_rectangle(.12,.08,.012,quarter_segments=4),.0015,.0008),
    ('rounded_high',rounded_rectangle(.12,.08,.012,quarter_segments=16),.0015,.0008),
    ('concave_ridge',[(-.06,-.04),(.06,-.04),(.06,0),(0,0),(0,.04),(-.06,.04)],-.001,.001),
]:
    o,a,b,r=check(name,outline,depth,bevel);results[name]=r
assert results['rounded_high']['after']['triangles']>results['rounded_low']['after']['triangles']
# Explicit invalid edits, with source and object count unchanged.
bad=[]
def reject(name,fn):
    old=snap(o);n=len(bpy.data.objects)
    try:fn()
    except ValueError as e:bad.append(dict(test=name,reason=str(e)));assert snap(o)==old and len(bpy.data.objects)==n
    else:raise AssertionError(name)
profile=seam_profile(.006,.001,belt_width_m=.016,bevel_m=.0005)
reject('mismatched rails',lambda:refine_belt(o,a,b[1:]+b[:1],profile,max_offset_m=.002))
reject('offset budget',lambda:refine_belt(o,a,b,profile,max_offset_m=.0002))
reject('excessive miter',lambda:refine_belt(o,a,b,profile,max_offset_m=.002,max_miter=1.1))
reject('collapsed ring',lambda:refine_belt(o,a,b,seam_profile(.006,.05,belt_width_m=.016),max_offset_m=.06))
reject('reversed profile',lambda:refine_belt(o,a,b,[dict(at_m=.008,offset_m=-.001),dict(at_m=.006,offset_m=0)],max_offset_m=.002))
# Rounded U profile on the same type of pre-existing belt. Check actual
# generated station positions against analytic support offsets.
o,a,b=fixture('rounded U',rounded_rectangle(.12,.08,.012,quarter_segments=8))
steps=rounded_seam_profile(.008,.002,belt_width_m=.016,lip_radius_m=.0006,bottom_radius_m=.0005,segments=8,floor_material_index=1)
q,r=refine_belt(o,a,b,steps,max_offset_m=.003)
assert r['max_actual_offset_error_m']<1e-6
assert len(steps)==36 and r['after']['triangles']>1000
assert sum(f.material_index==1 for f in q.data.polygons)==len(a)
results['rounded_u']=r
reject('incomplete selected belt',lambda:trace_belt(o,[f.index for f in o.data.polygons if set(f.vertices)<=set(a+b)][:-1]))
print('RESULT',json.dumps(dict(variants=results,negative_controls=bad)))

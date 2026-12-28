import sys,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import bpy,numpy as np
from agentmesh.pose_fit_blender import capture,fitted_copy
from agentmesh.mesh_inspect import evaluated,overlaps

def tube(z,r,N=12,closed=False):
    p=np.array([[rad*np.cos(a),rad*np.sin(a),h] for h,rad in zip(z,r) for a in np.arange(N)*2*np.pi/N]);f=[]
    for j in range(len(z)-1):
        for i in range(N):
            a=j*N+i;b=j*N+(i+1)%N;c=b+N;d=a+N;f.extend([[a,b,c],[a,c,d]])
    if closed:
        for i in range(1,N-1):f.extend([[0,i+1,i],[(len(z)-1)*N,(len(z)-1)*N+i,(len(z)-1)*N+i+1]])
    return p,np.array(f)

def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    data=bpy.data.armatures.new('Rig');rig=bpy.data.objects.new('Rig',data);bpy.context.collection.objects.link(rig);bpy.context.view_layer.objects.active=rig;rig.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    # Both rest bones share the joint origin; independent bones provide
    # exact authored transform matrices in this controlled rig fixture.
    for name in ('root','bend'):
        b=data.edit_bones.new(name);b.head=(0,0,0);b.tail=(0,0,.1)
    bpy.ops.object.mode_set(mode='OBJECT')
    pb=rig.pose.bones['bend'];pb.rotation_mode='XYZ'
    # local X rotation on a +Z-oriented bone; native capture checks mapping.
    for frame,angle in enumerate([0,35,-35,55,20,-20,45],1):
        pb.rotation_euler=(np.deg2rad(angle),0,0);pb.keyframe_insert('rotation_euler',frame=frame)
    def make(name,p,f,shift):
        m=bpy.data.meshes.new(name);m.from_pydata(p.tolist(),[],f.tolist());m.update();o=bpy.data.objects.new(name,m);bpy.context.collection.objects.link(o)
        groups=[o.vertex_groups.new(name=k) for k in ('root','bend')]
        w=np.clip((p[:,2]+.045+shift)/.09,0,1)
        for i,g in enumerate(w):
            groups[0].add([i],float(1-g),'REPLACE');groups[1].add([i],float(g),'REPLACE')
        mod=o.modifiers.new('Skin','ARMATURE');mod.object=rig;mod.use_bone_envelopes=False;mod.use_deform_preserve_volume=False
        return o
    z=np.linspace(-.12,.12,9);p,f=tube(z,np.full(9,.04),closed=True);body=make('Body',p,f,0)
    p,f=tube(z[1:-1],np.array([.045,.042,.041,.041,.041,.042,.045]));gar=make('Garment',p,f,.008)
    uv=gar.data.uv_layers.new(name='UVMap');mat=bpy.data.materials.new('Fabric');gar.data.materials.append(mat)
    for face in gar.data.polygons:
        for k in face.loop_indices:
            vi=gar.data.loops[k].vertex_index;uv.data[k].uv=(vi%12/12,vi//12/6)
    bpy.context.scene.frame_set(1);bpy.context.view_layer.update();return gar,body

if __name__=='__main__':
    a=sys.argv[sys.argv.index('--')+1:];out=Path(a[1]);gar,body=build()
    if a[0]=='capture':
        out.mkdir(parents=True,exist_ok=False);r=capture(gar,body,[1,2,3,4],['root','bend'],out/'source.json')
        (out/'settings.json').write_text(json.dumps(dict(pins=list(range(12))+list(range(72,84)),clearance_m=.002,max_move_m=.012,max_edge_strain=.25,iterations=20)))
    else:
        old=np.array([tuple(v.co) for v in gar.data.vertices]);uv=[tuple(x.uv) for x in gar.data.uv_layers.active.data];groups=[[(g.group,g.weight) for g in v.groups] for v in gar.data.vertices]
        fit,r=fitted_copy(gar,body,out/'source.json',out/'fit')
        assert np.array_equal(old,[tuple(v.co) for v in gar.data.vertices]);assert [tuple(x.uv) for x in fit.data.uv_layers.active.data]==uv
        assert groups==[[(g.group,g.weight) for g in v.groups] for v in fit.data.vertices];assert fit.modifiers[0].object==gar.modifiers[0].object
        assert fit.data.materials[0]==gar.data.materials[0] and bpy.context.scene.frame_current==1
        extra=[]
        for frame in (5,6,7):
            bpy.context.scene.frame_set(frame);bpy.context.view_layer.update()
            p,f=evaluated(fit);bp,bf=evaluated(body)
            pairs=overlaps(p,f,bp,bf)['pair_count'];selfpairs=overlaps(p,f)['pair_count']
            assert pairs==selfpairs==0
            extra.append(dict(frame=frame,body_intersection_pairs=pairs,self_intersection_pairs=selfpairs))
        bpy.context.scene.frame_set(1);bpy.context.view_layer.update()
        r['heldout_poses']=extra
        r.update(uv_exact=True,weights_exact=True,rig_retained=True,frame_restored=True)
    print('RESULT',json.dumps(r))

import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import bpy,numpy as np
from agentmesh.rounded_refine import trace_quad_strip,refine_strip
from agentmesh.core import mat
from agentmesh.mesh_inspect import evaluated
bpy.ops.wm.read_factory_settings(use_empty=True)

def fixture(name,rx,rz):
    # Closed housing with a molded top-side corner. Existing panels and
    # both end sections are intentionally preserved. Interior cross
    # sections have radial ripple and uneven angular spacing.
    n,m=7,13;vertices=[];rows=[];faces=[];strip=[];step=m+3
    for j,y in enumerate(np.linspace(-.06,.06,n)):
        row=[]
        vertices.extend([(-.05,y,-.03),(.05,y,-.03)])
        for k,t in enumerate(np.linspace(0,np.pi/2,m)):
            interior=0<j<n-1 and 0<k<m-1
            a=t+(.021*np.sin(k*1.8+j*.6) if interior else 0)
            ripple=(.00022*np.sin(k*2.4+j*.9) if interior else 0)
            row.append(len(vertices))
            vertices.append((.05-rx+(rx+ripple)*np.cos(a),y,.03-rz+(rz+ripple)*np.sin(a)))
        vertices.append((-.05,y,.03));rows.append(row)
    for j in range(n-1):
        for k in range(step):
            l=(k+1)%step
            if 2<=k<2+m-1:strip.append(len(faces))
            faces.append([j*step+k,(j+1)*step+k,(j+1)*step+l,j*step+l])
    faces.extend([list(range(step)),list(reversed(range((n-1)*step,n*step)))])
    mesh=bpy.data.meshes.new(name);mesh.from_pydata(vertices,[],faces);mesh.update()
    ob=bpy.data.objects.new(name,mesh);bpy.context.collection.objects.link(ob)
    ob.location=(.032,-.011,.017)
    ob.data.materials.append(mat(name+' body',(.3,.2,.1)));ob.data.materials.append(mat(name+' molded',(.2,.2,.2)))
    for i in strip:mesh.polygons[i].use_smooth=True;mesh.polygons[i].material_index=1
    uv=mesh.uv_layers.new(name='Authored UV')
    for i,d in enumerate(uv.data):d.uv=((i%31)/31,(i%19)/19)
    group=ob.vertex_groups.new(name='Authored group');group.add(rows[3],.7,'REPLACE')
    bpy.context.view_layer.update();return ob,rows,strip

def snap(o):
    return dict(p=[tuple(v.co) for v in o.data.vertices],faces=[tuple(f.vertices) for f in o.data.polygons],
      uv=[tuple(x.uv) for x in o.data.uv_layers.active.data],mats=[f.material_index for f in o.data.polygons],smooth=[f.use_smooth for f in o.data.polygons])

results={}
for name,rx,rz in [('circle',.012,.012),('ellipse',.012,.008)]:
    o,rows,faces=fixture(name,rx,rz);before=snap(o)
    traced=trace_quad_strip(o,faces,rows[0]);assert traced==rows
    cp,r=refine_strip(o,traced,[1,0,0],[0,0,1],mode=name,max_move_m=.001,max_edge_strain=.5,analytic_normals=True)
    assert snap(o)==before
    after=snap(cp);assert all(after[k]==before[k] for k in before if k!='p')
    assert abs(cp.vertex_groups['Authored group'].weight(rows[3][4])-.7)<1e-6
    x=np.array(before['p']);y=np.array(after['p']);rms=[];rad=[];angle=[]
    for row in rows:
        q=y[row];c=np.array([.05-rx,q[0,1],.03-rz]);rel=q-c
        theta=np.linspace(0,np.pi/2,len(row));target=c+np.column_stack([rx*np.cos(theta),np.zeros(len(row)),rz*np.sin(theta)])
        rms.append([float(np.sqrt(np.mean(np.sum((x[row]-target)**2,axis=1)))),float(np.sqrt(np.mean(np.sum((q-target)**2,axis=1))))])
        rad.extend(abs(np.sqrt((rel[:,0]/rx)**2+(rel[:,2]/rz)**2)-1))
        e0=q[1]-q[0];e1=q[-1]-q[-2]
        angle.extend([float(np.rad2deg(np.arcsin(abs(e0[0])/np.linalg.norm(e0)))),float(np.rad2deg(np.arcsin(abs(e1[2])/np.linalg.norm(e1))))])
    assert max(rad)<2e-6 and max(z[1] for z in rms)<1e-7
    assert r['analytic_shading']['max_target_normal_error_deg']<.15 and r['analytic_shading']['max_unselected_normal_change_deg']<.15
    r.update(max_normalized_section_error=float(max(rad)),rms_before_m=float(np.sqrt(np.mean(np.square(np.array(rms)[:,0])))),rms_after_m=float(np.sqrt(np.mean(np.square(np.array(rms)[:,1])))),max_endpoint_chord_angle_deg=max(angle),uv_material_group_preserved=True,trace_verified=True)
    results[name]=r
bad=[]
for name,fn in [
 ('missing strip cell',lambda:trace_quad_strip(o,faces[:-1],rows[0])),
 ('incompatible circular rails',lambda:refine_strip(o,rows,[1,0,0],[0,0,1],max_move_m=.001)),
 ('pinned imperfect interior',lambda:refine_strip(o,rows,[1,0,0],[0,0,1],mode='ellipse',pinned_vertices=[rows[3][4]],max_move_m=.001)),
 ('movement budget',lambda:refine_strip(o,rows,[1,0,0],[0,0,1],mode='ellipse',max_move_m=.00001)),
 ('nonorthogonal ellipse normals',lambda:refine_strip(o,rows,[1,0,0],[.3,0,1],mode='ellipse',max_move_m=.001))]:
    try:fn()
    except ValueError as e:bad.append(dict(test=name,reason=str(e)))
    else:raise AssertionError(name)
# A signed concave circular transition between nonorthogonal supports.
# Explicit open strip, rotated in world space. The test uses an actual
# triangle mesh rather than the quad tracing workflow.
from mathutils import Matrix
n,m=5,9;phi=np.deg2rad(60);radius=-.015;verts=[];rr=[];ff=[]
for j,y in enumerate(np.linspace(-.04,.04,n)):
    rr.append([])
    for k,t in enumerate(np.linspace(0,phi,m)):
        rr[-1].append(len(verts));r=radius+(.00012*np.sin(k*2+j) if 0<j<n-1 and 0<k<m-1 else 0)
        verts.append((r*np.cos(t),y,r*np.sin(t)))
for a,b in zip(rr,rr[1:]):
    for k in range(m-1):ff.extend([[a[k],a[k+1],b[k+1]],[a[k],b[k+1],b[k]]])
mesh=bpy.data.meshes.new('Concave strip');mesh.from_pydata(verts,[],ff);mesh.update()
c=bpy.data.objects.new('Concave strip',mesh);bpy.context.collection.objects.link(c)
for f in mesh.polygons:f.use_smooth=True
c.rotation_euler=(.2,-.4,.1);bpy.context.view_layer.update()
rot=np.array(c.matrix_world.to_3x3());start=rot@np.array([1,0,0]);end=rot@np.array([np.cos(phi),0,np.sin(phi)])
# Outward normals point into the concave cavity; verify orientation.
assert np.dot(np.asarray(mesh.polygons[0].normal),[1,0,0])>0
cp,r=refine_strip(c,rr,start,end,max_move_m=.0003,max_edge_strain=.2,analytic_normals=True)
assert all(abs(row['radii_m'][0]-radius)<1e-7 for row in r['sections'])
assert r['max_target_error_m']<1e-7
results['concave']=r
print('RESULT',json.dumps(dict(variants=results,negative_controls=bad)))

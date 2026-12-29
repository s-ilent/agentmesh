"""Author independent secondary UVs on existing textured assets, without changing UV0."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys
import time

import bpy
import numpy as np

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("runtime",type=Path)
p.add_argument("out",type=Path)
p.add_argument("assets",nargs="+",type=Path)
p.add_argument("--page-size",type=int,default=1024)
p.add_argument("--padding",type=int,default=4)
p.add_argument("--packing",choices=["shape","fast"],default="shape")
a=p.parse_args(sys.argv[sys.argv.index("--")+1:])
assert a.page_size>=64 and a.padding>=2
a.out=a.out.resolve()
a.out.mkdir(parents=True,exist_ok=False)
wheel=(a.runtime/"wheel").resolve(strict=True)
sys.path.insert(0,str(wheel))
import uvunwrap
assert Path(uvunwrap.__file__).resolve().is_relative_to(wheel)
bpy.ops.wm.read_factory_settings(use_empty=True)
objects=[]
# Separate files represent distinct components, not shared linked instances.
for i,asset in enumerate(a.assets):
    prior=set(bpy.data.objects)
    assert bpy.ops.import_scene.gltf(filepath=str(asset.resolve()))=={"FINISHED"}
    new=[o for o in bpy.data.objects if o not in prior and o.type=="MESH"]
    assert new
    for j,o in enumerate(new):
        o.name=f"{i:02d}-{j:02d}-{asset.stem}"
        objects.append(o)

def snapshot(o):
    m=o.data
    v=np.array([tuple(v.co) for v in m.vertices],np.float32)
    loops=np.array([l.vertex_index for l in m.loops],np.uint32)
    faces=np.array([(p.loop_start,p.loop_total,p.material_index) for p in m.polygons],np.int32)
    normals=np.array([tuple(n.vector) for n in m.corner_normals],np.float32)
    uv=np.array([tuple(l.uv) for l in m.uv_layers[0].data],np.float32)
    return {"geometry":hashlib.sha256(v.tobytes()+loops.tobytes()+faces.tobytes()).hexdigest(),
            "normals":hashlib.sha256(normals.tobytes()).hexdigest(),
            "uv0":hashlib.sha256(uv.tobytes()).hexdigest(),
            "materials":[m.name for m in m.materials],
            "matrix":np.array(o.matrix_world).tolist()}

def image_hashes():
    result={}
    for image in bpy.data.images:
        if image.source!="FILE" or not image.size[0]:
            continue
        pixels=np.empty(len(image.pixels),np.float32)
        image.pixels.foreach_get(pixels)
        result[image.name]=hashlib.sha256(pixels.tobytes()).hexdigest()
    return result

before=[snapshot(o) for o in objects]
images_before=image_hashes()
assert images_before
inputs=[]
records=[]
for o in objects:
    m=o.data
    assert len(m.uv_layers)==1,"This example adds UV1; do not overwrite existing UV sets"
    assert m.uv_layers[0].active_render
    m.calc_loop_triangles()
    # Use world-space positions for real texel density. Preserve mesh data.
    pos=np.array([tuple(o.matrix_world@v.co) for v in m.vertices],np.float32)
    faces=np.array([tuple(t.vertices) for t in m.loop_triangles],np.uint32)
    loops=np.array([tuple(t.loops) for t in m.loop_triangles],np.int32)
    polys=np.array([t.polygon_index for t in m.loop_triangles],np.uint32)
    materials=np.array([m.polygons[t.polygon_index].material_index for t in m.loop_triangles],np.uint32)
    explicit={tuple(sorted(e.vertices)) for e in m.edges if e.use_seam}
    seams=np.array([[tuple(sorted((int(f[k]),int(f[(k+1)%3])))) in explicit
                      for k in range(3)] for f in faces],np.uint8)
    inputs.append(uvunwrap.Mesh(pos,faces,polygons=polys,face_materials=materials,seams=seams))
    records.append((faces,loops,polys,materials,pos))

start=time.perf_counter()
atlas=uvunwrap.generate(inputs,page_size=a.page_size,padding=a.padding,
                        packing=a.packing,block_align=True)
duration=time.perf_counter()-start
assert atlas.page_count==1 and atlas.width==atlas.height==a.page_size
assert len(atlas.meshes)==len(objects)
triangles=[]
chart_ids=[]
rows=[]
for o,(faces,loops,polys,materials,pos),result in zip(objects,records,atlas.meshes):
    xref=np.asarray(result.xref,dtype=np.int64)
    ix=np.asarray(result.indices,dtype=np.int64).reshape(-1,3)
    uv=np.asarray(result.corner_uvs,dtype=np.float32).reshape(-1,3,2)
    pages=np.asarray(result.page)
    charts=np.asarray(result.chart)
    assert np.array_equal(xref[ix],faces),"Triangle correspondence changed"
    assert np.all(pages[ix]==0) and np.all(charts[ix]>=0),"Missing or ignored face"
    assert np.all(charts[ix]==charts[ix][:,:1])
    assert np.isfinite(uv).all() and np.all((uv>=0)&(uv<=1))
    # A triangulated n-gon has multiple triangle corners sharing one loop.
    # The upstream polygon input guarantees a consistent UV at that loop.
    corner=np.full((len(o.data.loops),2),np.nan,np.float32)
    for loop,xy in zip(loops.ravel(),uv.reshape(-1,2)):
        if np.isfinite(corner[loop]).all():
            assert np.allclose(corner[loop],xy,rtol=0,atol=1e-7),"Polygon loop split"
        corner[loop]=xy
    assert np.isfinite(corner).all()
    layer=o.data.uv_layers.new(name="LightmapUV")
    layer.data.foreach_set("uv",corner.ravel())
    o.data.uv_layers.active_index=0
    o.data.uv_layers[0].active_render=True
    o.data.update()
    triangles.extend(corner[loops])
    chart_ids.extend(charts[ix[:,0]])
    rows.append({"name":o.name,"triangles":len(faces),"charts":len(set(charts[ix[:,0]].tolist())),
                 "source_vertices":len(pos),"loops":len(corner)})
assert [snapshot(o) for o in objects]==before,"Existing geometry, normals, UV0 or materials changed"
assert image_hashes()==images_before
# The original host audit is executed outside Blender using these arrays.
np.savez_compressed(a.out/"lightmap-triangles.npz",triangles=np.asarray(triangles),chart=np.asarray(chart_ids))
for o in bpy.context.selected_objects:o.select_set(False)
for o in objects:o.select_set(True)
bpy.context.view_layer.objects.active=objects[0]
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(a.out/"lightmap.blend"))
assert bpy.ops.export_scene.gltf(filepath=str(a.out/"lightmap.glb"),export_format="GLB",
    use_selection=True,export_texcoords=True,export_normals=True,export_tangents=True,export_apply=True)=={"FINISHED"}
report={"blender":bpy.app.version_string,"uvunwrap":uvunwrap.__version__,"page_size":a.page_size,
        "padding":a.padding,"block_align":True,"packing":a.packing,"seconds":duration,
        "atlas_charts":atlas.chart_count,"utilization":atlas.utilization,"texels_per_unit":atlas.texels_per_unit,
        "objects":rows,"source_images":len(images_before),"original_mesh_uv0_normals_materials_preserved":True,
        "source_image_pixels_preserved":True}
(a.out/"report.json").write_text(json.dumps(report,indent=2)+"\n")
print(json.dumps(report,indent=2))

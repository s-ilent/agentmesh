"""Native mount and mesh-data sharing check on the validated BIM example."""
import sys,json
from pathlib import Path
import bpy
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from agentmesh.visual_fitout_blender import verify_backing,instantiate
config_path, result_path = map(Path, sys.argv[sys.argv.index("--")+1:])
config=json.loads(config_path.read_text())
result=json.loads(result_path.read_text())
scene=bpy.context.scene
def accept(ob,s):
    return ob.get("bim_kind")=="finish" and ob.get("bim_material")==("Wall" if s["kind"]=="wall" else "Ceiling")
errors=verify_backing(scene,result,config["assets"],accept)
print("MOUNT_BACKING",len(result["placements"]),errors,flush=True)
assert not errors
# Test-only mesh receivers, not an art review. Verify existing UV/material data
# sharing and all poses without creating an asset proxy deliverable.
assets=config["assets"]; prototypes={}
for name,a in assets.items():
    w,h,d=a["size"]
    mesh=bpy.data.meshes.new("test-only "+name)
    mesh.from_pydata([(x,y,z) for z in (0,d) for y in (-h/2,h/2) for x in (-w/2,w/2)],[],
                     [(0,2,3,1),(4,5,7,6),(0,1,5,4),(2,6,7,3),(0,4,6,2),(1,3,7,5)])
    mesh.update()
    mesh.uv_layers.new(name="UVMap");mesh.uv_layers.new(name="Lightmap")
    mesh.materials.append(bpy.data.materials.new("test "+name))
    prototypes[name]=bpy.data.objects.new("test "+name,mesh)
col=bpy.data.collections.new("test-only instancing");scene.collection.children.link(col)
obs=instantiate(scene,result,assets,prototypes,col)
assert len(obs)==len(result["placements"])
for p,ob in zip(result["placements"],obs):
    assert ob.data==prototypes[p["asset"]].data
    assert len(ob.data.uv_layers)==2
    assert ob["visual_fitout_id"]==p["id"]
    for row_a,row_b in zip(ob.matrix_world,p["matrix"]):
        assert all(abs(a-b)<1e-6 for a,b in zip(row_a,row_b))
# Reject a non-rigid placement without partial output.
invalid=json.loads(json.dumps(result))
invalid["placements"][0]["matrix"][0][0]*=2
invalid["placements"][0]["matrix"][1][1]+=1
target=bpy.data.collections.new("invalid test");scene.collection.children.link(target)
try:
    instantiate(scene,invalid,assets,prototypes,target)
except ValueError:
    assert not target.objects
else:
    raise AssertionError("Non-rigid placement accepted")
print("INSTANCE_TEST_PASS",len(obs),len(set(o.data for o in obs)),flush=True)

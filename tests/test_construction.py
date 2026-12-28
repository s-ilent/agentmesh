"""Integration fixture: dimensioned ventilated module with screw donors and proxy heads."""

# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import sys, os, json, math, zipfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bpy, bmesh
from agentmesh import construction as c
from agentmesh.core import mat, diagnostics, select
out=Path(sys.argv[sys.argv.index("--")+1]);out.mkdir(parents=True,exist_ok=True)
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
bpy.context.scene.unit_settings.scale_length=1
plastic=mat("ABS",(.08,.10,.12),.38)
metal=mat("Steel",(.32,.34,.37),.24,1)
case=c.box("Enclosure",(.18,.10,.025),(0,0,.0125),plastic)
rib=c.box("Vent rib",(.002,.052,.003),(-.05,0,.027),plastic)
c.repeat_mesh(rib,21,(.005,0,0),apply=True)
d=diagnostics(rib)
assert d["vertices"]==21*8 and d["nonmanifold_edges"]==0,d
assert abs(rib.dimensions.x-.102)<1e-6,rib.dimensions
report={"blender":bpy.app.version_string,"rib_array":d}
high=[];low=[]
for i,(x,y) in enumerate([(-.075,-.037),(.075,-.037),(-.075,.037),(.075,.037)]):
    h=c.bolt_donor(f"Screw {i} donor",diameter=.003,length=.006,head_diameter=.0055,head_height=.003,pitch=.0005,minor_diameter=.0024,location=(x,y,.019),material=metal)
    l=c.screw_runtime(f"Screw {i} runtime",diameter=.0055,height=.003,top=(x,y,.028),material=metal)
    high.append(h);low.append(l)
report["screw_donors"]=[diagnostics(h) for h in high]
report["screw_runtime"]=[diagnostics(l) for l in low]
assert all(d["nonmanifold_edges"]==0 and d["degenerate_faces"]==0 for d in report["screw_runtime"]+report["screw_donors"])
assert all(abs(h.dimensions.x-.0055)<.00015 and abs(h.dimensions.z-.009)<.0006 for h in high),[tuple(h.dimensions) for h in high]
report["screw_triangles"]={"donor":sum(d["triangles"] for d in report["screw_donors"]),"runtime":sum(d["triangles"] for d in report["screw_runtime"])}
print("SCREWS",report["screw_triangles"],flush=True)
# Tissue dual topology control: closed icosphere -> closed polygonal surface.
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2,radius=.015,location=(0,0,.06))
src=bpy.context.object;before=diagnostics(src)
dual=c.dual_pattern(src);after=diagnostics(dual)
assert src!=dual and diagnostics(src)==before
assert after["nonmanifold_edges"]==0 and after["faces"]!=before["faces"],after
report["dual"]={"original":before,"dual":after}
print("DUAL",before,after,flush=True)
center,radius=c.enclosing_sphere([case,rib,*low])
pts=[o.matrix_world@v.co for o in [case,rib,*low] for v in o.data.vertices]
assert max((p-center).length for p in pts)<=radius+1e-8
center2,radius2=c.enclosing_sphere([case,rib,*low])
assert (center-center2).length<1e-8 and abs(radius-radius2)<1e-8
report["enclosing_sphere"]={"center_m":list(center),"radius_m":radius,"points":len(pts)}
g=c.repeat_group()
archive=c.export_node_source(g,out/"node_export","AgentMeshRepeat")
with zipfile.ZipFile(archive) as z:
    for n in z.namelist():
        if n.endswith(".py"): compile(z.read(n),n,"exec")
report["node_export"]=archive.name
(out/"construction.json").write_text(json.dumps(report,indent=2))
print("PASS construction",flush=True)

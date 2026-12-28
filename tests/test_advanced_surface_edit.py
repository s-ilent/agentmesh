import sys,json,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import bpy,numpy as np
from agentmesh import primitives,curved_topology,mesh_edit
from agentmesh.mesh_inspect import evaluated
from agentmesh.core import diagnostics
bpy.ops.wm.read_factory_settings(use_empty=True)
# Dense closed cylinder-like lathe with smooth curved sides and protected
# top/bottom shoulder edges, plus explicit label boundary at mid-height.
profile=[(.028,-.04),(.03,-.04),(.03,-.03),(.031,-.02),(.032,-.01),(.033,0),(.032,.01),(.031,.02),(.03,.03),(.03,.04),(.028,.04)]
# close along inner bore; two long planar rings protect aperture.
o=primitives.lathe("curved shell",profile,segments=48)
bpy.context.view_layer.update()
p,f=evaluated(o);labels=(p[f].mean(1)[:,2]>0).astype(int)
before=diagnostics(o)
q,r=curved_topology.simplify(o,ratio=.55,max_error_m=.002,max_sampled_distance_m=.0015,face_labels=labels,feature_angle_deg=40,max_volume_error=.05)
assert r["after"]<r["before"] and r["protected_edges"]>0 and diagnostics(o)==before
assert r["max_sampled_distance_m"]<=.0015
# Explicit negative control: missing protected edge.
try:curved_topology.simplify(o,protected_edges=[(0,99999)])
except ValueError:pass
else:raise AssertionError("Invalid edge accepted")
print("RESULT",json.dumps({k:v for k,v in r.items() if k not in ("face_labels","source_vertex_ids")}))

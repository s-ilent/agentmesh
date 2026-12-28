import sys,json,copy,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import trimesh,numpy as np
from agentmesh.components import build,structural_profile,tongue_joint
root=Path(__file__).resolve().parents[1]
def run():
    spec=json.loads((root/'examples/manufactured-components.json').read_text())
    m,meshes,r=build(spec);assert len(m['parts'])==17 and len(meshes)==9
    assert build(spec)==(m,meshes,r)
    for v in meshes.values():
        t=trimesh.Trimesh(vertices=v['vertices'],faces=v['faces'],process=False)
        assert t.is_watertight and t.is_winding_consistent and t.volume>0 and t.nondegenerate_faces().all()
    w,h,t=.06,.04,.004
    expected={'tube':w*h-(w-2*t)*(h-2*t),'angle':t*(w+h-t),'i':2*w*t+(h-2*t)*t,'channel':w*t+2*(h-t)*t,'slotted_rail':w*t+2*(h-t)*t+2*.008*t}
    for kind,area in expected.items():assert abs(r['components'][kind]['area_m2']-area)<1e-12
    a,b,s=tongue_joint(.09,.024,.004,.009,.008,.0005,.005)
    assert a.intersection(b).area==a.intersection(s).area==b.intersection(s).area==0
    assert abs(a.distance(b)-.0005)<1e-12
    assert a.distance(s)==b.distance(s)==0
    negative=[]
    for idx,key,value in [(4,'lip_m',.04),(5,'clearance_m',.02),(6,'slot_center_m',.01),(7,'blade_chord_m',.06),(7,'depth_m',.005)]:
        bad=copy.deepcopy(spec);bad['components'][idx][key]=value
        try:build(bad)
        except ValueError as e:negative.append(str(e))
        else:raise AssertionError(key)
    return dict(report=r,negatives=negative)
if __name__=='__main__':print(json.dumps(run(),indent=2))

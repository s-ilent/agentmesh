import sys,json,copy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np
from agentmesh.modules import panel_array,fit_axis
from agentmesh.metric_uv import project
from agentmesh.manifest import resolve

def run():
    spec=json.loads((Path(__file__).resolve().parents[1]/'examples/measured-panel-array.json').read_text())
    m,r=panel_array(spec);d=resolve(m)
    assert len(d['parts'])==20 and r['mount_count']==16
    assert max(v['holdout_max_error_m'] for v in r['grid'].values())<.0005
    assert r['min_radial_clearance_m']>.00048
    a=np.array([[0,0,0],[.4,0,0],[.4,.2,0],[0,.2,0]])
    b=a+[.6,0,0];u,e=project(a,[0,0,1],repeat_m=[.25,.5]);v,f=project(b,[0,0,1],repeat_m=[.25,.5])
    assert np.allclose(v-u,[2.4,0])
    negative=[]
    for name,fn in [('bad observation',lambda:fit_axis([dict(index=0,position_m=0),dict(index=1,position_m=.6),dict(index=2,position_m=1.3)],max_error_m=.001)),('overlapping holdout',lambda:fit_axis([dict(index=0,position_m=0),dict(index=1,position_m=.6)],holdout=[dict(index=0,position_m=0)],max_error_m=.001)),('blocked shaft',lambda:panel_array({**spec,'hardware':{**spec['hardware'],'hole_radius_m':.002}})),('head outside panel',lambda:panel_array({**spec,'mount_inset_m':.003})),('warped face',lambda:project(a+[[0,0,0],[0,0,0],[0,0,.01],[0,0,0]],[0,0,1]))]:
        try:fn()
        except ValueError as x:negative.append(dict(test=name,reason=str(x)))
        else:raise AssertionError(name)
    return dict(report=r,parts=len(d['parts']),metric_phase_delta=(v-u)[0].tolist(),negative_controls=negative)
if __name__=='__main__':print(json.dumps(run(),indent=2))

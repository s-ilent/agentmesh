import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np
from test_pose_fit import fixture
from agentmesh.corrective import train,evaluate,blend_weights

def run():
    p,f,w,poses,pins=fixture((0,35,-35,55,20,-20,45))
    controls={r['name']:float(r['name']) for r in poses}
    bank,report=train(p,f,w,poses,controls,training=['0','35','-35','55'],pins=pins,max_move_m=.012,max_edge_strain=.25,margin_m=.0015)
    assert report['holdout_count']==3
    for k in bank['knots']:assert np.allclose(evaluate(bank,k),bank['shapes_m'][bank['knots'].index(k)])
    assert np.allclose(evaluate(bank,45),(evaluate(bank,35)+evaluate(bank,55))/2)
    assert np.allclose(evaluate(bank,45)[pins],p[pins])
    for k in (-36,56):
        try:blend_weights(bank['knots'],k)
        except ValueError:pass
        else:raise AssertionError('Extrapolation accepted')
    return report
if __name__=='__main__':print(json.dumps(run(),indent=2))

"""Graph-ring extraction and native profile regression."""
import sys,tempfile,unittest
from pathlib import Path
import numpy as np
from programming import preset,run_native
from plant_mesh import load
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'examples/authoring'))
from reference_tree import branch_profile,raw_groups

class ReferenceTree(unittest.TestCase):
    def test_rotated_atlas_branch(self):
        # Two four-vertex rings (seam duplicates) and a closed tip.
        p=[];u=[];f=[]
        for y,r in [(0,.2),(.7,.1)]:
            for i in range(5):
                a=(i%4)*np.pi/2
                p.append([r*np.cos(a),y,r*np.sin(a)])
                u.append([.8-y*.4,.2+i*.03])
        p.append([0,1,0]);u.append([.4,.26])
        for i in range(4):
            f.extend([[i,i+1,i+6],[i,i+6,i+5],[i+5,i+6,10]])
        part=dict(position=np.array(p),uv=np.array(u),index=np.array(f))
        o=branch_profile(part,part['index'],True)
        self.assertEqual((o['rows'],o['cols']),(2,4))
        self.assertTrue(np.allclose(o['rings'][0][0],o['rings'][0][-1]))
        self.assertFalse(np.allclose(o['uv_rings'][0][0],o['uv_rings'][0][-1]))
        self.assertTrue(np.allclose(o['rings'][-1],[[0,1,0]]*5))
        with tempfile.TemporaryDirectory() as d:
            spec=preset('treegen','Prayer Plant',42,height=1,spread=1,detail='closeup',resolution=128)
            path=Path(d)/'native'
            info=run_native(ROOT/'examples/authoring/reconstruct_organs.mjs',spec,path,{'organs':[o]})
            self.assertEqual(info['triangles'],16)
            part=load(path)[1][0]
            self.assertTrue(np.allclose(part['position'][0],o['rings'][0][0],atol=1e-6))
            self.assertTrue(np.allclose(part['uv'][4],o['uv_rings'][0][-1],atol=1e-6))

    def test_duplicate_leaves_not_merged(self):
        p=np.array([[0,0,0],[1,0,0],[0,1,0]]*2)
        f=np.array([[0,1,2],[3,4,5]])
        self.assertEqual(len(raw_groups(dict(position=p,index=f))),2)

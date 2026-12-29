"""Regression tests for source-level organ reconstruction and input transport."""
import json,sys,tempfile,unittest
from pathlib import Path
import numpy as np
import trimesh
from programming import preset,run_native
from plant_mesh import load
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'examples/authoring'))
from reference_organs import edge_groups,lamina,tube

class ReferenceOrgans(unittest.TestCase):
    def test_touching_leaves_remain_separate(self):
        # Two triangle strips touch at one vertex, not an edge.
        p=np.array([[0,0,0],[1,1,0],[-1,1,0],[0,2,0],[1,3,0],[-1,3,0],[0,4,0]],dtype=np.float32)
        uv=np.array([[.5,0],[1,.5],[0,.5],[.5,1],[1,.5],[0,.5],[.5,1]],dtype=np.float32)
        f=np.array([[0,1,2],[1,3,2],[3,4,5],[4,6,5]],dtype=np.uint32)
        self.assertEqual(sorted(map(len,edge_groups(dict(position=p,uv=uv,index=f)))),[2,2])
        o=lamina(dict(position=p,uv=uv),f[:2],8,2)
        self.assertEqual(len(o['mid']),9)
        self.assertTrue(np.allclose(o['mid'][4],[0,1,0]))

    def test_native_world_space_and_large_input(self):
        o=dict(kind='lamina',rows=4,cols=2,
            left=[[10,2,30],[9.9,2.5,30],[10,3,30]],
            mid=[[10,2,30],[10,2.5,30.04],[10,3,30]],
            right=[[10,2,30],[10.1,2.5,30],[10,3,30]],
            uv_left=[[.2,.1],[.1,.5],[.2,.9]],
            uv_mid=[[.2,.1],[.2,.5],[.2,.9]],
            uv_right=[[.2,.1],[.3,.5],[.2,.9]])
        t=dict(kind='tube',rows=4,cols=6,
            centres=[[10,1,30],[10,1.5,30],[10,2,30]],
            radii=[[.01],[.02],[.01]],uv_left=[[.1,.1],[.1,.5],[.1,.9]],uv_right=[[.2,.1],[.2,.5],[.2,.9]])
        payload={'organs':[o,t],'transport_test':'x'*160000}
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'native'
            s=preset('treegen','Prayer Plant',42,height=.8,spread=1.2,detail='closeup',resolution=128)
            info=run_native(ROOT/'examples/authoring/reconstruct_organs.mjs',s,path,payload)
            p=load(path)[1][0]
            self.assertEqual(info['triangles'],64)
            self.assertTrue(np.allclose(p['position'][0],[10,2,30],atol=1e-5))
            self.assertTrue(np.allclose(p['uv'][0],[.2,.1]))
            self.assertAlmostEqual(info['bounds']['min'][1],1,places=5)
            self.assertAlmostEqual(info['bounds']['max'][1],3,places=5)
            self.assertEqual(len(json.loads((path/'program_parameters.json').read_text())['transport_test']),160000)
            glb=trimesh.load(path/'plant.glb',force='scene',process=False)
            self.assertEqual(sum(len(x.faces) for x in glb.geometry.values()),64)

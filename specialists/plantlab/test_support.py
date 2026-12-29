"""Integration tests for native and experimental support adapters."""
import unittest,tempfile,json
from pathlib import Path
import numpy as np
import trimesh
from plant import bridge,envelope,generate
from plant_mesh import load
class SupportTests(unittest.TestCase):
 def recipe(self):
    return envelope('eztree',bridge('eztree','recipe',{'species':'Trellis','seed':41563}))
 def test_grid_export_lod_and_placement(self):
    with tempfile.TemporaryDirectory() as d:
        root=Path(d);r=self.recipe()
        a=generate(r,root/'a',show_support=True)
        b=generate(r,root/'b',origin=[2,3,4],yaw=90,scale=.1,show_support=True)
        ap=load(root/'a')[1][0]['position'];bp=load(root/'b')[1][0]['position']
        expected=ap[:,[2,1,0]]*np.array([.1,.1,-.1])+[2,3,4]
        np.testing.assert_allclose(bp,expected,atol=2e-5)
        self.assertEqual(a['inspection']['triangles'],b['inspection']['triangles'])
        self.assertAlmostEqual(b['inspection']['support']['medianDistance'],.1*a['inspection']['support']['medianDistance'],places=6)
        self.assertTrue((root/'b'/'support.glb').exists())
        self.assertTrue(all(x['kind']=='support' for x in load(root/'b'/'context')[1]))
        scene=trimesh.load(root/'b'/'plant.glb',force='scene',process=False)
        self.assertEqual(sum(len(m.faces) for m in scene.geometry.values()),b['inspection']['triangles'])
        l=generate(r,root/'lod',lod=1,show_support=True)
        self.assertLess(l['inspection']['triangles'],a['inspection']['triangles'])
        self.assertEqual(l['inspection']['support'],a['inspection']['support'])
 def test_mesh_attraction(self):
    with tempfile.TemporaryDirectory() as d:
        root=Path(d);r=self.recipe();m=trimesh.creation.box(extents=[3,4,.1]);m.apply_translation([0,2,-.2]);m.export(root/'wall.glb')
        a=generate(r,root/'a',scale=.1,support_mesh=root/'wall.glb')
        b=generate(r,root/'b',scale=.1,support_mesh=root/'wall.glb')
        self.assertEqual(a['inspection']['support']['mode'],'experimental-mesh-attraction')
        self.assertEqual(a['inspection']['support'],b['inspection']['support'])
        self.assertEqual((root/'a'/'part0_position.bin').read_bytes(),(root/'b'/'part0_position.bin').read_bytes())
        self.assertTrue((root/'a'/'support.glb').exists())
        c=generate(r,root/'c',scale=.1)
        self.assertNotEqual((root/'a'/'part0_position.bin').read_bytes(),(root/'c'/'part0_position.bin').read_bytes())
 def test_bad_support(self):
    with tempfile.TemporaryDirectory() as d:
        root=Path(d);r=self.recipe();r['recipe']['options']['trellis']['spacing']=0
        with self.assertRaises(ValueError):generate(r,root/'bad',show_support=True)
        self.assertFalse((root/'bad').exists())
        with self.assertRaises(ValueError):generate(self.recipe(),root/'badscale',scale=0)
        self.assertFalse((root/'badscale').exists())
if __name__=='__main__':unittest.main(verbosity=2)

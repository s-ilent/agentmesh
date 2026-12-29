
import json, tempfile, unittest, zipfile, os
from pathlib import Path
import numpy as np
import trimesh
from plant import bridge,envelope,generate
from plant_mesh import load
class VineTests(unittest.TestCase):
 def setup_case(self,d):
    m=trimesh.creation.box([2,2,.2]);m.apply_translation([0,1,0]);host=d/'wall.glb';m.export(host)
    r=envelope('vine',bridge('vine','recipe',{'species':'Path-guided ivy','seed':42}))
    r['recipe']['strokes']=[[{'position':[x,y,.1],'normal':[0,0,1]} for x,y in [(-.6,.2),(-.4,.9),(.2,1.6)]]]
    r['recipe']['settings'].update(extend=0,branchDensity=3,branchLength=.25,flowerDensity=2)
    return host,r
 def test_catalogue(self):
    self.assertEqual(bridge('vine','list',{})[0]['key'],'Path-guided ivy')
    self.assertEqual(len(bridge('vine','inspect',{'species':'Path-guided ivy'})['parameters']),10)
 def test_native_quality_and_determinism(self):
    with tempfile.TemporaryDirectory() as t:
     d=Path(t);host,r=self.setup_case(d)
     a=generate(r,d/'a',support_mesh=host);b=generate(r,d/'b',support_mesh=host,lod=1);generate(r,d/'repeat',support_mesh=host)
     self.assertLess(b['inspection']['triangles'],a['inspection']['triangles'])
     self.assertEqual(a['inspection']['stats']['strokes'],b['inspection']['stats']['strokes'])
     for f in (d/'a').glob('*.bin'):self.assertEqual(f.read_bytes(),(d/'repeat'/f.name).read_bytes())
     p=next(p for p in load(d/'a')[1] if p['kind']=='leaf');self.assertTrue(np.any(p['textures']['albedo'][:,:,3]==0))
     self.assertTrue(np.any(p['textures']['albedo'][:,:,3]==255))
     scene=trimesh.load(d/'a'/'plant.glb',force='scene',process=False);self.assertEqual(sum(len(m.faces) for m in scene.geometry.values()),a['inspection']['triangles'])
     self.assertTrue((d/'a'/'support.glb').exists())
 def test_bloom(self):
    with tempfile.TemporaryDirectory() as t:
     d=Path(t);host,r=self.setup_case(d)
     r['recipe']['bloom']='open';a=generate(r,d/'open',support_mesh=host)
     self.assertTrue(any(p['kind']=='flower' for p in a['inspection']['parts']))
 def test_bad_stroke(self):
    with tempfile.TemporaryDirectory() as t:
     d=Path(t);host,r=self.setup_case(d)
     r['recipe']['strokes'][0][0]['position']=[10,10,10]
     with self.assertRaises(RuntimeError):generate(r,d/'bad',support_mesh=host)
     self.assertFalse((d/'bad').exists())
     with self.assertRaises(ValueError):generate(r,d/'missing')
if __name__=='__main__':unittest.main()

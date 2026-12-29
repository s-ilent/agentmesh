
import tempfile, unittest, json, hashlib
from pathlib import Path
import numpy as np
import trimesh
from plant import bridge, envelope, generate
from plant_mesh import load
from overgrowth import Native, leaf_texture, host_mesh
class OvergrowthTests(unittest.TestCase):
 def recipe(self,s):
    return envelope('overgrowth',bridge('overgrowth','recipe',{'species':s,'seed':42}))
 def wall(self,d):
    sc=trimesh.Scene()
    for name,c,e in [('wall',[0,1.5,0],[3,3,.2]),('window_glass',[0,1.5,.12],[1,1,.04])]:
        m=trimesh.creation.box(extents=e);m.apply_translation(c);sc.add_geometry(m,node_name=name,geom_name=name)
    f=d/'wall.glb';sc.export(str(f));return f
 def test_catalogue_schema(self):
    self.assertIn('Ivy on host',[x['key'] for x in bridge('overgrowth','list',{})])
    self.assertEqual(len(Native().schema),53)
 def test_host_lods_determinism(self):
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp);f=self.wall(d);r=self.recipe('Ivy on host')
        r['recipe']['host']['ground_margin']=.4
        r['recipe']['params'].update({'climber.budget':600,'climber.seeds':4,'climber.roofSeeds':2})
        a=generate(r,d/'a',support_mesh=f);b=generate(r,d/'b',support_mesh=f,lod=1)
        c=generate(r,d/'c',support_mesh=f)
        self.assertEqual(a['inspection']['stats'],b['inspection']['stats'])
        self.assertGreater(a['inspection']['stats']['climbers'],0)
        self.assertEqual(a['inspection']['stats']['trees'],0)
        self.assertLess(b['inspection']['triangles'],a['inspection']['triangles'])
        for f in (d/'a').glob('*_position.bin'):
            self.assertEqual(f.read_bytes(),(d/'c'/f.name).read_bytes())
        tags=a['inspection']['support']['tags'];self.assertTrue(any(x['tag']=='noGrow' for x in tags))
        self.assertTrue(any(x['tag']=='ground' for x in tags))
        sc=trimesh.load(d/'a'/'plant.glb',force='scene',process=False)
        self.assertEqual(sum(len(m.faces) for m in sc.geometry.values()),a['inspection']['triangles'])
        raw=np.load(d/'a'/'native_streams.npz')
        self.assertEqual(len(raw['index']),a['inspection']['triangles'])
        self.assertTrue((d/'a'/'support.glb').is_file())
 def test_standalone(self):
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp)
        for s in ['Round bush','Oak','Grass tuft']:
            r=self.recipe(s);r['recipe']['size']=.45
            a=generate(r,d/s)
            self.assertGreater(a['inspection']['triangles'],0)
 def test_bad_parameters(self):
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp);r=self.recipe('Round bush');r['recipe']['params']['climber.step']=100
        with self.assertRaises(ValueError):generate(r,d/'bad')
        self.assertFalse((d/'bad').exists())
        with self.assertRaises(ValueError):generate(self.recipe('Ivy on host'),d/'missing')
 def test_mask(self):
    a=leaf_texture(1)
    self.assertEqual(a.shape,(256,256,4))
    self.assertTrue(np.any(a[:,:,3]==0));self.assertTrue(np.any(a[:,:,3]==255))
if __name__=='__main__':unittest.main()

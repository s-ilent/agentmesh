"""Integration tests: run after offline setup. Temporary outputs are removed."""
import json, subprocess, sys, tempfile, unittest, hashlib, os
from pathlib import Path
import trimesh
from plant import bridge, envelope, generate, merge
from plant_mesh import load,metrics,import_mesh
ROOT=Path(__file__).parent
class Toolkit(unittest.TestCase):
 def test_catalogs(self):
    for engine,species in [('treegen','Monstera'),('seedthree','whiteOak'),('eztree','Bush 1')]:
        self.assertIn(species,[s['key'] for s in bridge(engine,'list',{})])
        self.assertTrue(bridge(engine,'inspect',{'species':species}))
 def test_generation(self):
    with tempfile.TemporaryDirectory() as d:
        for e,s,n in [('treegen','Monstera',10700),('seedthree','whiteOak',50992),('eztree','Bush 1',13872)]:
            spec=envelope(e,bridge(e,'recipe',{'species':s,'seed':42}))
            out=Path(d)/e;result=generate(spec,out)
            self.assertEqual(result['inspection']['triangles'],n)
            sc=trimesh.load(out/'plant.glb',force='scene',process=False)
            self.assertEqual(sum(len(m.faces) for m in sc.geometry.values()),n)
            other=Path(d)/(e+'_repeat');generate(spec,other)
            for f in out.glob('*_position.bin'):self.assertEqual(f.read_bytes(),(other/f.name).read_bytes())
            lod=Path(d)/(e+'_lod');v=generate(spec,lod,lod=1)
            self.assertLess(v['inspection']['triangles'],n)
            with self.assertRaises(FileExistsError):generate(spec,out)
        imp=Path(d)/'ref';r=import_mesh(Path(d)/'treegen'/'plant.glb',imp)
        self.assertEqual(r['triangles'],10700)
 def test_custom_definition(self):
    with tempfile.TemporaryDirectory() as d:
        s=json.loads((ROOT/'examples/ornamental.json').read_text())
        r=generate(s,Path(d)/'custom')
        self.assertEqual(r['inspection']['recipe']['species'],'ornamentalTest')
        self.assertGreater(r['inspection']['triangles'],0)
        self.assertTrue(all(p['materialSource']=='placeholder' for p in r['inspection']['parts']))
 def test_invalid_recipe(self):
    with tempfile.TemporaryDirectory() as d:
        out=Path(d)/'bad'
        with self.assertRaises(RuntimeError):generate(envelope('treegen',{'species':'Not a plant'}),out)
        self.assertFalse(out.exists())
 def test_review(self):
    from preview import render,sheet
    with tempfile.TemporaryDirectory() as d:
        s=envelope('treegen',bridge('treegen','recipe',{'species':'Bird of Paradise','seed':42}))
        out=Path(d)/'plant';generate(s,out);parts=load(out)[1]
        im=render(parts,35,12,160);self.assertEqual(im.size,(160,160))
        self.assertGreater(len(im.getcolors(160*160)),10)
        dest=Path(d)/'sheet.png';sheet([('test',parts)],dest,160,(0,90));self.assertTrue(dest.exists())
if __name__=='__main__':unittest.main(verbosity=2)

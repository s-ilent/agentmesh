import tempfile, unittest, json
from pathlib import Path
import numpy as np
import trimesh
from programming import preset,run_native
from plant import generate
from plant_mesh import load
ROOT=Path(__file__).resolve().parent

class NativeAuthoring(unittest.TestCase):
    def test_native_brush(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            s=preset('treegen','Prayer Plant',42,height=.56,detail='closeup',
                natureOverrides={'count':16,'width':.185},resolution=128)
            program=ROOT/'examples/authoring/orbifolia.mjs'
            a=run_native(program,s,p/'a');b=run_native(program,s,p/'b')
            self.assertEqual(a['triangles'],13664)
            self.assertEqual(a['triangles'],b['triangles'])
            self.assertAlmostEqual(a['dimensions_xyz'][1],.56,places=5)
            self.assertEqual((p/'a/part0_position.bin').read_bytes(),(p/'b/part0_position.bin').read_bytes())
            self.assertEqual(set(load(p/'a')[1][0]['textures']),{'albedo','normal','orm'})
            sc=trimesh.load(p/'a/plant.glb',force='scene',process=False)
            self.assertEqual(sum(len(m.faces) for m in sc.geometry.values()),a['triangles'])
    def test_metadata_retained(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);s=preset('treegen','Prayer Plant',42,natureOverrides={'count':8,'width':.15})
            generate(s,p/'a')
            self.assertEqual(json.loads((p/'a/plant.json').read_text())['recipe']['natureOverrides'],s['recipe']['natureOverrides'])
            s['recipe']['natureOverrides']['count']=10000
            with self.assertRaises(RuntimeError):generate(s,p/'bad')
            self.assertFalse((p/'bad').exists())
    def test_explicit_execution_only(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            s=preset('eztree','Bush 1')
            with self.assertRaises(ValueError):run_native(ROOT/'examples/authoring/orbifolia.mjs',s,p/'bad')
            self.assertFalse((p/'bad').exists())

    def test_rounded_clump(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            s=preset('treegen','Prayer Plant',42,height=.56,detail='closeup',
                     natureOverrides={'count':14,'width':.185},resolution=128)
            info=run_native(ROOT/'examples/authoring/orbifolia_clump.mjs',s,p/'clump')
            self.assertEqual(info['triangles'],11956)
            self.assertAlmostEqual(info['dimensions_xyz'][1],.56,places=5)
            self.assertTrue(np.isfinite(load(p/'clump')[1][0]['color']).all())

    def test_profile_and_atlas(self):
        import sys
        sys.path.insert(0,str(ROOT/'examples/authoring'))
        from reference_refinement import transfer_atlas
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);s=preset('treegen','Prayer Plant',42,height=1,
                detail='closeup',resolution=128)
            leaf={'stem':[[0,0,0],[0,.4,0]],'midrib':[[0,.4,0],[0,.7,.15],[0,1,.2]],
                  'side':[1,0,0],'width':.14,'stem_widths':[.02,.02],
                  'edges':[[[-.012,.4,0],[.012,.4,0]],[[-.14,.7,.15],[.14,.7,.15]],[[-.005,1,.2],[.005,1,.2]]],
                  'blade_start':1,
                  'atlas':[[[.10,.1],[.15,.1],[.2,.1]],[[.10,.3],[.15,.3],[.2,.3]],
                           [[.04,.6],[.15,.6],[.26,.6]],[[.14,.9],[.15,.9],[.16,.9]]]}
            params={'leaves':[leaf]}
            info=run_native(ROOT/'examples/authoring/reconstruct_profile.mjs',s,p/'profile',params)
            self.assertEqual(info['triangles'],384)
            part=load(p/'profile')[1][0]
            ref={'textures':{'albedo':np.full((4,4,4),255,dtype=np.uint8)},'alpha':.4}
            remapped=transfer_atlas(part,params,ref)
            self.assertEqual(len(remapped['uv']),234)
            self.assertTrue(np.allclose(remapped['uv'][-1],[.16,.9]))
            self.assertTrue(np.array_equal(remapped['position'],part['position']))
            self.assertIsNone(remapped['color'])

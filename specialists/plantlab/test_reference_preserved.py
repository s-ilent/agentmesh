"""Run with PLANT_PRESERVED_REFERENCE pointing to A.glb, B.glb, C.glb."""
import json, os, tempfile, unittest, sys
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'examples/authoring'))
from reference_preserved import inspect, build, read_glb, accessor, EXPECTED

@unittest.skipUnless(os.environ.get('PLANT_PRESERVED_REFERENCE'),'Provide original GLBs')
class Preserve(unittest.TestCase):
    def source(self,v):return Path(os.environ['PLANT_PRESERVED_REFERENCE'])/(v+'.glb')
    def neutral(self,v):
        source=self.source(v);recipe=inspect(source,v)
        self.assertEqual(recipe['triangle_counts'],EXPECTED[v])
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp)/'corrected.glb';build(source,recipe,p)
            a,ab=read_glb(source);b,bb=read_glb(p)
            self.assertEqual(ab,bb)
            self.assertEqual(a['meshes'][0]['primitives'],b['meshes'][0]['primitives'])
            for k in a:
                if k!='meshes':self.assertEqual(a[k],b[k])
    def test_a(self):self.neutral('A')
    def test_b(self):self.neutral('B')
    def test_c(self):self.neutral('C')
    def test_edit_complete_leaf(self):
        source=self.source('A');recipe=inspect(source,'A')
        g=next(g for g in recipe['groups'] if g['kind']=='leaf_and_petiole')
        recipe['edits']=[dict(organ=g['id'],yaw_degrees=12)]
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp)/'edited.glb';build(source,recipe,p)
            a,ab=read_glb(source);b,bb=read_glb(p)
            pr=a['meshes'][0]['primitives'][0];attrs=pr['attributes']
            x=accessor(a,ab,attrs['POSITION']);y=accessor(b,bb,attrs['POSITION'])
            ix=np.asarray(g['vertices']);rest=np.setdiff1d(np.arange(len(x)),ix)
            self.assertFalse(np.array_equal(x[ix],y[ix]))
            self.assertTrue(np.array_equal(x[rest],y[rest]))
            self.assertTrue(np.allclose(np.linalg.norm(x[ix]-x[ix][0],axis=1),
                np.linalg.norm(y[ix]-y[ix][0],axis=1),atol=5e-6))
            for k,i in attrs.items():
                if k not in ('POSITION','NORMAL','TANGENT'):
                    self.assertTrue(np.array_equal(accessor(a,ab,i),accessor(b,bb,i)))
            self.assertTrue(np.array_equal(accessor(a,ab,pr['indices']),accessor(b,bb,pr['indices'])))
    def test_reject_wrong_source(self):
        r=inspect(self.source('A'),'A');r['source_sha256']='wrong'
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaises(ValueError):build(self.source('A'),r,Path(temp)/'out.glb')

import unittest,tempfile
from pathlib import Path
import numpy as np
from solver import BodyField,compose_controls,replace_obj_vertices
from build_field import build
import trimesh
class Tests(unittest.TestCase):
    def setUp(self):
        self.a=np.array([[x,y,z] for x in (-.1,-.05,.05,.1) for y in (.02,.08,.14,.25,.8) for z in (-.1,.05)])
    def test_translation_all_policies(self):
        delta=np.array([.01,.02,-.03]);f=BodyField(self.a,self.a+delta)
        for policy in ('fitted','loose','layered','accessory','shoe','boot','boot_offset'):
            np.testing.assert_allclose(f.fit(self.a,policy),self.a+delta,atol=1e-9)
    def test_compose(self):
        a,b=compose_controls(self.a,self.a+2,self.a[::-1],self.a[::-1]+1);np.testing.assert_allclose(b-a,1)
    def test_sole_planarity(self):
        b=self.a*1.1;b[:,1]+=.02*np.sin(b[:,2]*10);f=BodyField(self.a,b);p=self.a[self.a[:,1]==.02];q=f.fit(p,'boot');self.assertLess(np.ptp(q[q[:,0]>0,1]),1e-12)
    def test_obj_uv_topology(self):
        f=BodyField(self.a,self.a+1)
        with tempfile.TemporaryDirectory() as d:
            a=Path(d)/'a.obj';b=Path(d)/'b.obj';a.write_text('v 0 0 0\nv 1 0 0\nv 0 1 0\nvt 0 0\nvt 1 0\nvt 0 1\nvn 0 0 1\nusemtl test\nf 1/1/1 2/2/1 3/3/1\n');replace_obj_vertices(a,b,f,'fitted');s=b.read_text();self.assertIn('f 1/1 2/2 3/3',s);self.assertIn('usemtl test',s);self.assertIn('vt 1 0',s)
    def test_build_controls(self):
        a=trimesh.creation.icosphere(subdivisions=2);b=a.copy();b.apply_translation([0,.1,0]);A,B,_,missing=build(a,b,{'sections':[{'name':'torso','axis':1,'rings':7,'angles':16,'source':{'levels':[-.7,.7]},'target':{'levels':[-.6,.8]}}]});self.assertFalse(missing);np.testing.assert_allclose(B-A,np.broadcast_to([0,.1,0],A.shape),atol=1e-8)
if __name__=='__main__':unittest.main()

import unittest
import numpy as np
from strain import EdgeStrain, anatomical_lengths
class StrainTests(unittest.TestCase):
 def setUp(self):
  self.v=np.array([[0.,0,0],[1,0,0],[0,1,0],[1,0,0],[1,1,0]])
  self.f=np.array([[0,1,2],[3,4,2]])
 def test_projection_and_weld(self):
  g=EdgeStrain(self.v,self.f);p=self.v.copy();p[1]=[3,0,0];p[3]=[3,0,0];p[4]=[3,1,0]
  with self.assertRaises(ValueError):g.require(p)
  q=g.project(g.weld(p),iterations=1000)[g.inv];g.require(q);np.testing.assert_array_equal(q[1],q[3])
 def test_compression(self):
  g=EdgeStrain(self.v,self.f);q=g.project(g.weld(self.v*.2),iterations=1000)[g.inv];g.require(q)
 def test_independent_scale(self):
  a=np.array([[x,y,z] for x in [-1.,0,1] for y in [-1.,0,1] for z in [-1.,0,1]])
  g=EdgeStrain(self.v,self.f);l=anatomical_lengths(g,a,a*1.2,sigma=2.0);np.testing.assert_allclose(l/g.length,1.2,atol=.001)
 def test_invalid_input(self):
  with self.assertRaises(ValueError):EdgeStrain(self.v,self.f,lower=1.1)
  with self.assertRaises(ValueError):EdgeStrain(self.v,self.f,np.zeros(5))
 def test_nonfinite_candidate_rejected(self):
  g=EdgeStrain(self.v,self.f);p=self.v.copy();p[0,0]=np.nan
  with self.assertRaises(ValueError):g.require(p)
 def test_body_field_gate(self):
  from solver import BodyField
  a=np.array([[x,y,z] for x in [-1.,0,1] for y in [-1.,0,1] for z in [-1.,0,1]])
  field=BodyField(a,a*1.2);p=field.fit_bounded(self.v,self.f);g=EdgeStrain(self.v,self.f);EdgeStrain(self.v,self.f,anatomical_lengths(g,field.a,field.b)).require(p)
if __name__=='__main__':unittest.main()

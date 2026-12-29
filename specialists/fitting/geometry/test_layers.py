import unittest
import numpy as np
from scipy.spatial.transform import Rotation
from layers import host_transport,islands,layer_fit
from posture import transport_controls
class Layers(unittest.TestCase):
 def test_local_rigid(self):
  a=np.random.default_rng(7).normal(size=(100,3))*.01;p=a[:6]+.002;r=Rotation.from_euler('xyz',[10,20,30],degrees=True).as_matrix();b=a@r+np.array([.1,.2,.3]);q,_=host_transport(p,a,b);np.testing.assert_allclose(q,p@r+[.1,.2,.3],atol=1e-10)
 def test_host_unchanged(self):
  a=np.array([[0,0,0],[.01,0,0],[0,.01,0],[.01,.01,0],[0,0,.002],[.005,0,.002],[0,.005,.002]]);f=np.array([[0,1,2],[1,3,2],[4,5,6]]);p=a.copy();p[:4,2]+=.01;q,host=layer_fit(a,f,p);np.testing.assert_array_equal(q[host],p[host]);np.testing.assert_allclose(q[~host],a[~host]+[0,0,.01],atol=1e-10)
 def test_morph_controls(self):
  a=np.array([[0.,0,0],[1,0,0],[0,1,0]]);f=np.array([[0,1,2]]);c=np.array([[.2,.2,0],[.1,.1,0]]);d=a+[0,0,.2];q=transport_controls(c,a,f,d,[True,False]);np.testing.assert_allclose(q,c+[[0,0,.2],[0,0,0]])
if __name__=='__main__':unittest.main()

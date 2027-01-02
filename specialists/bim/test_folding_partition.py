"""Regression of linked offset hinges and track-constrained guides."""
import math
import unittest
from agentmesh.articulation import folding_link,motion_pose
from agentmesh.folding_partition import folding_plan


class FoldingPartitionTest(unittest.TestCase):
    def test_linked_chain(self):
        for n in (2,4,6,8):
            p=folding_plan(.052+.65*n,2.45,n)
            L,d,a=p["pitch"],p["depth"],p["angle"]
            self.assertLess(p["parking"],p["span"]*.35)
            for f in (0.,.2,.5,.8,1.):
                theta=a*(1-f)
                for i in range(n):
                    x,y,r=folding_link(L,d,theta,i)
                    X,Y,_=folding_link(L,d,theta,i+1)
                    q=-d if i%2==0 else d
                    self.assertAlmostEqual(x+L*math.cos(r)-q*math.sin(r),X)
                    self.assertAlmostEqual(y+L*math.sin(r)+q*math.cos(r),Y)
                    if i%2==0:self.assertAlmostEqual(y,0.)

    def test_mirrored_world_motion(self):
        p=folding_plan(3.2,2.45,4)
        for side in (-1,1):
            for i in range(5):
                x,y,a=folding_link(p["pitch"],p["depth"],p["angle"],i)
                meta=dict(kind="fold",pivot=[7-side*y,4+x,3.55],fold=dict(
                    pitch=p["pitch"],depth=p["depth"],angle=p["angle"],index=i,
                    axis=[0.,1.],side=side,rotate=i<4))
                pos,r=motion_pose(meta,0.)
                self.assertEqual(pos,meta["pivot"]);self.assertEqual(r,0.)
                X,Y,_=folding_link(p["pitch"],p["depth"],0.,i)
                pos,r=motion_pose(meta,1.)
                self.assertAlmostEqual(pos[0],7-side*Y)
                self.assertAlmostEqual(pos[1],4+X)
                self.assertAlmostEqual(r,-side*a if i<4 else 0.)

    def test_invalid_dimensions(self):
        for span,n in ((1.,4),(3.,3),(9.,4)):
            with self.assertRaises(ValueError):folding_plan(span,2.45,n)


if __name__=="__main__":unittest.main()

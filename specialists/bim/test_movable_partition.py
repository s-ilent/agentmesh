"""Focused geometric regressions for independently transported leaves."""
import math
import unittest
from shapely.geometry import Point
from agentmesh.movable_partition import movable_plan,track_layers
from agentmesh.articulation import motion_pose,path_driver_expressions


class MovablePartitionTest(unittest.TestCase):
    def test_panel_routes_and_track_junctions(self):
        for n in (2,4,6,8):
            p=movable_plan(.052+.75*n,2.45,n)
            for i,keys in enumerate(p["paths"]):
                meta=dict(kind="path",pivot=[*keys[0][1:3],0.],keys=keys)
                expressions=path_driver_expressions(meta)
                for j in range(n*16+1):
                    f=j/(n*16)
                    pos,angle=motion_pose(meta,f)
                    self.assertLess(p["track"].distance(Point(*pos[:2])),1e-9)
                    for expression,v in zip(expressions,(*pos[:2],angle)):
                        self.assertAlmostEqual(eval(expression,{"__builtins__":{}},
                                                   {"f":f,"min":min,"max":max}),v)
                pos,angle=motion_pose(meta,1.)
                self.assertAlmostEqual(pos[0],p["junction"]+i*p["pitch"])
                self.assertAlmostEqual(pos[1],0.)
                self.assertAlmostEqual(angle,-math.pi/2)
            for name,region,lo,hi in track_layers(p["track"],p["head"]):
                self.assertTrue(region.is_valid)
                if name!="track roof":self.assertLess(region.intersection(p["track"].buffer(.010)).area,1e-9)

    def test_invalid_span(self):
        with self.assertRaises(ValueError):movable_plan(1.,2.45,8)


if __name__=="__main__":unittest.main()

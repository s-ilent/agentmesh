"""Focused fitted ceiling tests: nominal modules, rail seating and openings."""
import unittest
from shapely.geometry import box, Polygon
from agentmesh.suspended_ceiling import nominal_courses,grid_plan,baffle_plan,union

class SuspendedCeilingTest(unittest.TestCase):
    def test_nominal_modules(self):
        self.assertEqual(nominal_courses(0,.6,.6),[0,.6])
        self.assertEqual(len(nominal_courses(0,3,.6)),6)
        cuts=nominal_courses(0,3.23,.6)
        self.assertAlmostEqual(cuts[1],3.23-cuts[-2])
        for a,b in zip(cuts[1:-2],cuts[2:-1]):
            self.assertAlmostEqual(b-a,.6)

    def test_fitted_layers(self):
        shape=Polygon([(0,0),(3.4,0),(3.4,2),(2.4,3),(0,3)])
        terminal=box(.85,.85,1.25,1.25)
        empty=Polygon()
        flange,web,tiles,_=grid_plan(shape,.6,.024,terminal,empty)
        for g in (flange,web,*tiles.values()):
            self.assertLess(g.difference(shape).area,1e-7)
            self.assertLess(g.intersection(terminal).area,1e-7)
        self.assertLess(web.difference(flange).area,1e-7)
        for g in tiles.values():
            self.assertLess(g.intersection(web).area,1e-7)
        self.assertAlmostEqual(union([web,*tiles.values(),terminal]).intersection(shape).area,shape.area)
        rail=flange.representative_point().buffer(.008)
        with self.assertRaises(ValueError):grid_plan(shape,.6,.024,terminal,rail)

    def test_baffle_clipping(self):
        shape=Polygon([(0,0),(3,0),(3,2),(1,2),(1,3),(0,3)])
        blades,carriers,stations=baffle_plan(shape,.2,.045)
        self.assertTrue(stations)
        for g in blades+carriers:self.assertLess(g.difference(shape).area,1e-7)
        self.assertAlmostEqual(sum(g.area for g in blades),union(blades).area)

if __name__=="__main__":unittest.main()

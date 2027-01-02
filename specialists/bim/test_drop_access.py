"""Focused coverage of board cutouts and flush access floor construction."""
import unittest
from shapely.geometry import box, Polygon
from agentmesh.dropped_ceiling import plan as ceiling_plan
from agentmesh.access_floor import plan as floor_plan
from agentmesh.suspended_ceiling import union

class DropAccessTest(unittest.TestCase):
    def test_board_and_furring(self):
        g=Polygon([(0,0),(4,0),(4,2),(2,2),(2,4),(0,4)])
        hole=box(.8,.8,1.2,1.2)
        board,rails,stations=ceiling_plan(g,.6,hole)
        self.assertAlmostEqual(board.area+hole.area,g.area)
        self.assertLess(rails.intersection(hole).area,1e-8)
        self.assertTrue(stations)
        self.assertTrue(all(rails.covers(p.buffer(.006)) for p in stations))

    def test_access_floor_coverage(self):
        g=box(0,0,3.7,5.3)
        hole=box(1.4,1.2,1.6,1.4)
        tiles,seams,stations=floor_plan(g,.6,hole)
        self.assertAlmostEqual(union([*tiles.values(),seams,hole]).area,g.area)
        self.assertAlmostEqual(sum(t.area for t in tiles.values())+seams.area+hole.area,g.area)
        self.assertTrue(all(g.covers(p.buffer(.042)) and not hole.intersects(p.buffer(.042)) for p in stations))
        self.assertTrue(all(any(t.distance(p)<.075 for p in stations) for t in tiles.values()))

if __name__=="__main__":unittest.main()

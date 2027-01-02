"""Focused modular glazing and exterior shading planner checks."""
import unittest
from shapely.geometry import box
from agentmesh.curtain_wall import curtain_schedule,louvre_courses
from agentmesh.architectural_detail import glazing_grid

class CurtainWallTest(unittest.TestCase):
    def test_selected_spandrels_preserve_grid(self):
        style=dict(mullion_pitch=1.2,transoms=[])
        config=dict(transoms=[.65,1.85],opaque_bays=[[0,0],[1,2]])
        rows=curtain_schedule(3.15,.35,2.75,.055,style,config)
        reference=glazing_grid(3.15,.35,2.75,.055,1.2,transoms=config["transoms"])
        self.assertEqual([r for _,r in rows],[r for _,r in reference])
        self.assertEqual(sum(k=="spandrel" for k,_ in rows),2)
        self.assertEqual(sum(k=="pane" for k,_ in rows),7)
        for bays in ([[3,0]],[[0,0],[0,0]],[[-1,0]]):
            with self.assertRaises(ValueError):
                curtain_schedule(3.15,.35,2.75,.055,style,dict(config,opaque_bays=bays))

    def test_joined_louvre_courses(self):
        rows=louvre_courses(3.15,.35,2.75,projection=.36,pitch=.42)
        self.assertEqual(len(rows),6)
        for g,lo,hi in rows:
            self.assertEqual(g.geom_type,"Polygon")
            self.assertTrue(g.is_valid)
            self.assertGreaterEqual(lo,.35);self.assertLessEqual(hi,2.75)
            self.assertAlmostEqual(g.intersection(box(0,0,3.15,.275)).area,0.)
            self.assertAlmostEqual(g.intersection(box(-.08,0,0,.36)).area,.08*.36)
            self.assertAlmostEqual(g.intersection(box(3.15,0,3.23,.36)).area,.08*.36)
        for a,b in zip(rows,rows[1:]):
            self.assertAlmostEqual(b[1]-a[1],.42)
            self.assertLess(a[2],b[1])

if __name__=="__main__":unittest.main()

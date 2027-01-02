"""Focused glazing grid coverage and actual inclined course spacing."""
import math
import unittest
from shapely.geometry import box
from agentmesh.architectural_detail import gable_roof_section
from glazed_roof import grid
from build import union

class GlazedRoofTest(unittest.TestCase):
    def test_disjoint_grid_and_ridge(self):
        for angle in (10,24,45,60):
            section=gable_roof_section(6.4,angle,.65,.10)
            p=grid(4.2,3.2,.16,section,{"mullion_pitch":1.4,"slope_pitch":1.2})
            ridge=box(-4.2,-p["ridge"],4.2,p["ridge"])
            fields=[ridge]
            for field,rails,cells in p["halves"]:
                self.assertEqual(rails.geom_type,"Polygon")
                self.assertTrue(rails.is_valid)
                self.assertAlmostEqual(union([rails,*cells]).area,field.area,places=5)
                for cell in cells:
                    self.assertLess(cell.intersection(rails).area,1e-7)
                    x,y,X,Y=cell.bounds
                    self.assertLessEqual(X-x,1.4+1e-7)
                    self.assertLessEqual((Y-y)*math.hypot(1,section["slope"]),1.2+1e-7)
                fields.extend([rails,*cells])
            self.assertAlmostEqual(union(fields).area,8.4*6.4,places=5)
            self.assertAlmostEqual(sum(f.area for f in fields),8.4*6.4,places=5)

    def test_reject_invalid_sections(self):
        section=gable_roof_section(6.4,24,.65,.10)
        for options in ({"glass_depth":.12},{"mullion_pitch":.1},{"slope_pitch":0},{"unknown":1}):
            with self.assertRaises(ValueError):grid(4.2,3.2,.16,section,options)

if __name__=="__main__":unittest.main()

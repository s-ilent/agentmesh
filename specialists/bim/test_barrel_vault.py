"""Focused arc geometry and continuous rib coverage."""
import math
import unittest
from shapely.geometry import Polygon,box
from agentmesh.barrel_vault import plan,height
from agentmesh.curves import connected_triangle_shell
from build import prism,union

class BarrelVaultTest(unittest.TestCase):
    def test_arch_and_panel_schedule(self):
        for angle in (25,52,68):
            p=plan(8.4,6.4,.65,.10,.16,spring_angle=angle,slope_pitch=1.1)
            pts=p['stations'];self.assertAlmostEqual(height(p,0),.65+3.2*math.tan(math.radians(angle)/2))
            self.assertEqual(pts[0],(-3.2,.65));self.assertEqual(pts[-1],(3.2,.65))
            for a,b in zip(pts,pts[1:]):self.assertLessEqual(math.dist(a,b),1.1+1e-9)
            for f in p['facets']:
                self.assertAlmostEqual(height(p,f['a']),f['z'])
                self.assertAlmostEqual(height(p,f['b']),f['Z'])
            # Full-arch extrusion is one watertight mesh, not a pile of caps.
            shape=Polygon(pts+[(v,H+p['depth']) for v,H in reversed(pts)])
            m=prism(shape,*p['ribs'][0]);self.assertTrue(m.is_watertight and m.is_winding_consistent)
            self.assertTrue(connected_triangle_shell(m.faces))
            bands=[(-3.2,p['facets'][0]['low'])]+[(a['high'],b['low']) for a,b in zip(p['facets'],p['facets'][1:])]+[(p['facets'][-1]['high'],3.2)]
            fields=[box(a,-3.2,b,3.2) for a,b in p['ribs']]
            fields.extend(box(a,c,b,d) for a,b in p['bays'] for c,d in bands)
            fields.extend(box(a,f['low'],b,f['high']) for a,b in p['bays'] for f in p['facets'])
            self.assertAlmostEqual(sum(q.area for q in fields),8.4*6.4,places=5)
            self.assertAlmostEqual(union(fields).area,8.4*6.4,places=5)

    def test_invalid_sections(self):
        for opts in ({'spring_angle':90},{'glass_depth':.1},{'slope_pitch':0}):
            with self.assertRaises(ValueError):plan(8.4,6.4,.65,.10,.16,**opts)

if __name__=='__main__':unittest.main()

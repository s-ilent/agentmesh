"""Actual sectional fits of multi-plane curtain rails and infill."""
import math
import unittest
from shapely.geometry import LineString, box, Polygon
from shapely.affinity import affine_transform
import trimesh as tm
from agentmesh.corner_curtain import plan
from agentmesh.curves import connected_triangle_shell
from build import cross_section, union
from corner_curtains import prepare

class CornerCurtainTest(unittest.TestCase):
    def test_joined_rails_and_corner_posts(self):
        for turn in (-110,-90,-45,45,90,110):
            angle=math.radians(turn)
            pts=[(0,0),(3,0),(3+3*math.cos(angle),3*math.sin(angle))]
            p=plan(pts,3.25,transoms=[2.7],opaque_rows=[1],fins=.24)
            self.assertEqual(p['corners'],1)
            self.assertEqual(len(p['rails']),3)
            self.assertEqual(sum(k.startswith('corner-') for k,*_ in p['parts']),2)
            footprint=LineString(pts).buffer(p['depth']/2,cap_style='flat',join_style='mitre')
            for _,data in p['rails']:
                m=tm.Trimesh(data['vertices'],data['faces'],process=False)
                self.assertTrue(m.is_watertight and m.is_winding_consistent)
                self.assertTrue(connected_triangle_shell(m.faces))
                self.assertLess(cross_section(m,float(m.bounds[:,2].mean())).symmetric_difference(footprint).area,1e-5)
            fields=[(g,a,b) for _,g,a,b,role in p['parts'] if role!='SolarShade']
            for _,tr,(a,lo,b,hi),_ in p['panes']:
                g=affine_transform(box(a,-p['glass']/2,b,p['glass']/2),tr)
                fields.append((g,lo,hi))
            for i,(g,lo,hi) in enumerate(fields):
                for q,L,H in fields[i+1:]:
                    if min(hi,H)>max(lo,L)+1e-7:self.assertLess(g.intersection(q).area,1e-7)

    def test_cut_is_one_nonwalkable_corner_opening(self):
        room=box(0,0,6,5);wall=room.boundary.buffer(.12,join_style='mitre')
        recipe=dict(wall_thickness=.24,corner_curtain_walls=[dict(name='Corner',room='A',points=[[0,4.4],[0,0],[5.4,0]])])
        cuts=prepare(recipe,{'A':room},wall,[],3.25)
        self.assertEqual(len(cuts),1)
        _,cut,lo,hi=cuts[0]
        self.assertEqual((lo,hi),(0.,3.25));self.assertEqual(cut.geom_type,'Polygon')
        self.assertLess(cut.difference(wall).area,1e-7)
        with self.assertRaises(ValueError):prepare(recipe,{'A':room},wall,[('Existing',box(-.12,2,.12,3),.3,2.7)],3.25)
        recipe['corner_curtain_walls'][0]['points']=[[0,4.4],[0,0],[6,0]]
        with self.assertRaises(ValueError):prepare(recipe,{'A':room},wall,[],3.25)

if __name__=='__main__':unittest.main()

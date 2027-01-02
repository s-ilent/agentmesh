"""Focused geometry checks for light housings and concealed source positions."""
import unittest
from shapely.geometry import Point
from agentmesh.ceiling_lighting import plan

class CeilingLightingTest(unittest.TestCase):
    def test_joined_layers_and_source_seating(self):
        for kind in ("linear","cove","track"):
            spec=dict(kind=kind,points=[[0,0],[2,0]])
            if kind!="track":spec["points"].append([2,1.5])
            p=plan(spec,2.8)
            self.assertTrue(p["outer"].is_valid)
            layers=p["layers"]
            for i,(_,g,lo,hi,_) in enumerate(layers):
                self.assertTrue(g.is_valid)
                for _,h,l,u,_ in layers[i+1:]:
                    if min(hi,u)>max(lo,l)+1e-8:
                        self.assertLess(g.intersection(h).area,1e-8)
            emitters=[(g,lo,hi) for _,g,lo,hi,role in layers if role=="Light"]
            for source in p["lights"]:
                x,y,z=source["position"]
                self.assertTrue(any(g.covers(Point(x,y)) and (
                    0<z-hi<.004 if source["direction"]=="up" else 0<lo-z<.004)
                    for g,lo,hi in emitters))
            self.assertTrue(all(p["outer"].covers(q.buffer(.006)) for q in p["supports"]))

    def test_cove_masks_source(self):
        p=plan(dict(kind="cove",points=[[0,0],[2,0],[2,1.5]]),2.8)
        shelf=next(g for name,g,*_ in p["layers"] if name=="concealing shelf")
        led=next(g for name,g,*_ in p["layers"] if name=="upward strip")
        self.assertTrue(shelf.covers(led))
        self.assertTrue(all(q["direction"]=="up" for q in p["lights"]))

    def test_invalid_track(self):
        with self.assertRaises(ValueError):
            plan(dict(kind="track",points=[[0,0],[2,0]],spots=[.4,.42]),2.8)
        with self.assertRaises(ValueError):
            plan(dict(kind="track",points=[[0,0],[2,0],[2,1]]),2.8)

if __name__=="__main__":unittest.main()

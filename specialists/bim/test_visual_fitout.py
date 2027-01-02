"""Focused functional tests for visual fixture placement (no engineering model)."""
import json
from pathlib import Path
import unittest
import numpy as np
from shapely.geometry import box
from agentmesh.visual_fitout import Surface, measured_region, expand_rules, plan
from specialists.bim.visual_services import frame


class VisualFitoutTests(unittest.TestCase):
    def setUp(self):
        self.wall = Surface("wall", "room", "wall",
                            frame((0, 0, 0), (-1, 0, 0), (0, 0, 1)),
                            box(-4, 0, 0, 3).difference(box(-2.5, 0, -1.5, 2.2)))
        self.ceiling = Surface("ceiling", "room", "ceiling",
                               frame((0, 0, 3), (1, 0, 0), (0, -1, 0)),
                               box(0, -4, 4, 0))
        self.assets = {"plate": {"mount": "wall", "size": [.12, .12, .02]},
                       "vent": {"mount": "ceiling", "size": [.6, .3, .08]}}

    def test_measured_aperture(self):
        # Two coplanar patches with an actual gap, plus a rear-facing patch
        # and a patch on a different plane. None may fill the aperture.
        tri = np.array([[(a, b, z), (c, b, z), (c, d, z)]
                        for a, b, c, d, z in ((0, 0, 1, 1, 0), (2, 0, 3, 1, 0))])
        other = np.array([[(0, 0, 0), (1, 1, 0), (0, 1, 0)],
                          [(2, 0, 0), (3, 1, 0), (2, 1, 0)],
                          [(1, 0, 0), (1, 1, 0), (2, 0, 0)],
                          [(1, 0, .1), (2, 0, .1), (2, 1, .1)]])
        region = measured_region(np.concatenate([tri, other]), np.eye(4), box(0, 0, 3, 1))
        self.assertAlmostEqual(region.area, 2)
        self.assertFalse(region.intersects(box(1.1, .1, 1.9, .9)))

    def test_wall_opening_priority_and_lock(self):
        requests = [dict(id="plate-"+str(i), room="room", asset="plate",
                         point=[2, .1, 1.15], radius=1., priority=i) for i in range(2)]
        # Wall frame has inward +Y and local X reversed; correct room side is
        # Y positive. Both requests share a target in the real opening.
        result = plan([self.wall], self.assets, requests)
        self.assertEqual(len(result["placements"]), 2)
        self.assertEqual(result, plan([self.wall], self.assets, list(reversed(requests))))
        first, second = result["placements"]
        self.assertNotEqual(first["uv"], second["uv"])
        for p in result["placements"]:
            u, v = p["uv"]
            self.assertTrue(self.wall.region.covers(box(u-.08, v-.08, u+.08, v+.08)))
        lock = {first["id"]: dict(surface="wall", uv=first["uv"])}
        r = plan([self.wall], self.assets, requests, locks=lock, excluded=[second["id"]])
        self.assertEqual(r["placements"][0]["matrix"], first["matrix"])
        self.assertEqual(r["skipped"][0]["reason"], "excluded")
        r = plan([self.wall], self.assets, requests, locks={first["id"]: dict(surface="wall", uv=[-2, 1.15])})
        self.assertEqual(r["skipped"][0]["reason"], "locked pose obstructed")

    def test_semantic_density_and_relocation(self):
        anchors = [dict(id=f"bank-{i}", room="room", tags=["workstation"], point=[.5+i, .4, .9])
                   for i in range(3)]
        rules = [dict(id="power", target="workstation", asset="plate",
                      height_offset=.2, max_per_room=1)]
        requests = expand_rules([self.wall], anchors, rules)
        r = plan([self.wall], self.assets, requests)
        self.assertEqual(len(r["placements"]), 1)
        self.assertEqual(len(r["skipped"]), 2)
        self.assertTrue(all(q["reason"]=="room budget" for q in r["skipped"]))
        anchors[0]["point"] = [.8, .4, .9]
        moved = plan([self.wall], self.assets, expand_rules([self.wall], anchors, rules))
        self.assertEqual(r["placements"][0]["id"], moved["placements"][0]["id"])
        self.assertNotEqual(r["placements"][0]["matrix"], moved["placements"][0]["matrix"])

    def test_coordinated_ceiling_and_obstacle(self):
        rules = [dict(id="vent", target="ceiling_grid", asset="vent", spacing=5,
                      radius=.8, priority=10),
                 dict(id="other", target="ceiling_grid", asset="vent", spacing=5, radius=.8)]
        requests = expand_rules([self.ceiling], [], rules)
        obstacles = [dict(footprint=box(1.7, 1.7, 2.3, 2.3), z_interval=[2.8, 3.1])]
        r = plan([self.ceiling], self.assets, requests, obstacles)
        self.assertEqual(len(r["placements"]), 2)
        self.assertEqual(r, plan([self.ceiling], self.assets, requests[::-1], obstacles))
        for p in r["placements"]:
            x, y = p["uv"]
            self.assertFalse(box(x-.3, -y-.15, x+.3, -y+.15).intersection(obstacles[0]["footprint"]).area)
        self.assertNotEqual(*[p["uv"] for p in r["placements"]])
        blocked = plan([self.ceiling], self.assets, requests,
                       [dict(footprint=box(0, 0, 4, 4), z_interval=[2.8, 3.1])])
        self.assertFalse(blocked["placements"])

    def test_socket_transform(self):
        # Receiver uses its own model origin; the socket is offset.
        asset = dict(self.assets["plate"], socket=frame((.12, .05, -.04),
                                                        (1, 0, 0), (0, 1, 0)).tolist())
        r = plan([self.wall], {"plate": asset},
                 [dict(id="p", asset="plate", room="room", point=[1, .3, 1.2])])
        p = r["placements"][0]
        world_socket = np.array(p["matrix"]) @ np.array(asset["socket"])
        np.testing.assert_allclose(world_socket[:3, 3], self.wall.world(*p["uv"], .001), atol=1e-9)
        np.testing.assert_allclose(world_socket[:3, :3], self.wall.frame[:3, :3], atol=1e-9)


if __name__ == "__main__":
    unittest.main()

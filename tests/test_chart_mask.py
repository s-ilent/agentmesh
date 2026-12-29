"""Original-chart permission masks; no new asset geometry or Blender required."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
from agentmesh.chartmesh import raster_charts, mesh_digest
from finish_atlas import finish, sha
from chart_mask import inspect, select


class ChartMaskTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.build = Path(tmp.name)
        raw = self.build / "raw"
        raw.mkdir()
        # Two separate chart triangles, original labels and measured hits.
        uv = np.array([[[.125,.125],[.375,.125],[.125,.375]],
                       [[.625,.625],[.875,.625],[.625,.875]]], dtype=np.float64)
        ids = np.array([1,2], np.int32)
        vertices = np.arange(6, dtype=np.int32).reshape(2,3)
        positions = np.column_stack((uv.reshape(6,2), np.zeros(6)))
        offsets = np.repeat([[0.,0.,0.],[2.,0.,0.]], 3, axis=0)
        self.labels = raster_charts(uv,ids,16,16)
        self.hits = self.labels > 0
        np.savez_compressed(raw/"geometry.npz",uv=uv,chart=ids,vertices=vertices,
                            positions=positions,labels=self.labels,assembly_offsets=offsets)
        np.save(raw/"hits.npy", self.hits)
        coverage = dict(expected=int(self.hits.sum()),hits=int(self.hits.sum()),
                        missing=0,missing_by_chart={})
        (raw/"coverage.json").write_text(json.dumps(coverage))
        for name, value in [("albedo",(100,150,200)),("normal",(128,128,255)),
                            ("roughness",(128,128,128)),("metallic",(0,0,0))]:
            Image.fromarray(np.full((16,16,3),value,np.uint8)).save(raw/(name+".png"))
        meta=dict(schema=1,size=16,mesh_sha256=mesh_digest([uv,ids,vertices,positions]),
                  files={p.name:sha(p) for p in raw.iterdir()},coverage=coverage)
        (raw/"stage.json").write_text(json.dumps(meta))
        (self.build/"construction.json").write_text(json.dumps({"translations":{"PART_0":[0,0,0],"PART_1":[2,0,0]}}))
        (self.build/"manifest.resolved.json").write_text(json.dumps({"parts":[{"id":"base"},{"id":"dial"}]}))
        self.receipt = self.build/"finished/finished.json"

    def finish(self,reservations=None):
        finish(self.build/"raw",self.build/"finished",radius=2,levels=1,reservations=reservations)

    def test_part_and_chart_selection(self):
        self.finish()
        labels,owner,report = inspect(self.build)
        self.assertTrue(report["ownership_recorded"])
        a, selection = select(labels,owner,report,parts=["base"])
        b, _ = select(labels,owner,report,charts=[1])
        c, _ = select(labels,owner,report,charts=[1],interior_only=True)
        self.assertTrue(np.array_equal(a,b))
        self.assertTrue(np.array_equal(a,owner==1))
        self.assertTrue(np.array_equal(c,labels==1))
        self.assertGreater(a.sum(),c.sum())
        self.assertFalse(a[owner==2].any())
        self.assertFalse(a[owner==0].any())
        self.assertEqual(selection["selected_charts"],[1])

    def test_legacy_requires_explicit_policy(self):
        self.finish()
        old=json.loads(self.receipt.read_text())
        del old["padding_ownership"]
        self.receipt.write_text(json.dumps(old))
        with self.assertRaisesRegex(ValueError,"Legacy receipt"):
            inspect(self.build)
        _,_,report=inspect(self.build,legacy_standard=True)
        self.assertFalse(report["ownership_recorded"])
        self.assertTrue(report["finished_pixels_reproduced"])

    def test_reservations_are_bound_to_receipt(self):
        reservations = self.labels.copy()
        reservations[1:3,1:3] = 2
        self.finish(reservations=reservations)
        with self.assertRaisesRegex(ValueError,"padding mapping differs"):
            inspect(self.build)
        _,owner,report=inspect(self.build,reservations=reservations)
        self.assertTrue(report["ownership_recorded"])
        self.assertEqual(report["ownership_evidence"]["reservations_sha256"],mesh_digest([reservations]))
        self.assertTrue(np.all((owner==0)|(owner==reservations)))

    def test_tampered_input_or_finished_map_rejected(self):
        self.finish()
        path=self.build/"raw/hits.npy"
        old=path.read_bytes()
        path.write_bytes(old+b"x")
        with self.assertRaisesRegex(ValueError,"Stage digest mismatch"):
            inspect(self.build)
        path.write_bytes(old)
        path=self.build/"finished/albedo.png"
        Image.fromarray(np.zeros((16,16,3),np.uint8)).save(path)
        with self.assertRaisesRegex(ValueError,"Finished texture digest mismatch"):
            inspect(self.build)
        receipt=json.loads(self.receipt.read_text())
        receipt["textures"]["albedo.png"]=sha(path)
        self.receipt.write_text(json.dumps(receipt))
        with self.assertRaisesRegex(ValueError,"cannot be reproduced"):
            inspect(self.build)

    def test_unknown_or_shared_chart_selection(self):
        self.finish()
        labels,owner,report=inspect(self.build)
        with self.assertRaisesRegex(ValueError,"Unknown chart"):
            select(labels,owner,report,charts=[99])
        with self.assertRaisesRegex(ValueError,"Unknown part"):
            select(labels,owner,report,parts=["missing"])
        report["charts"][0]["parts"]=["base","dial"]
        with self.assertRaisesRegex(ValueError,"unselected parts"):
            select(labels,owner,report,parts=["base"])
        mask,_=select(labels,owner,report,parts=["base"],charts=[1])
        self.assertTrue(np.array_equal(mask,owner==1))


if __name__ == "__main__":
    unittest.main()

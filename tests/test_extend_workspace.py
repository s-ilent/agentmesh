"""Workspace extension controls using tiny pinned offline source archives."""
import hashlib
import io
import json
from pathlib import Path
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import extend_workspace as ex
import acquire_sources as ac


class ExtendTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="extend workspace ")
        self.addCleanup(self.tmp.cleanup)
        self.ws = Path(self.tmp.name) / "workspace"
        self.ws.mkdir()
        for sub in ("upstream", "pipeline", "construction"):
            (self.ws / sub).mkdir()
        self.archive = self.ws.parent / "sources.zip"
        self.records = {}
        with ZipFile(self.archive, "w") as z:
            for n in ("old", "new", "other"):
                raw = io.BytesIO()
                with tarfile.open(fileobj=raw, mode="w:gz") as t:
                    data = n.encode()
                    i = tarfile.TarInfo("pkg/file.txt")
                    i.size = len(data)
                    t.addfile(i, io.BytesIO(data))
                data = raw.getvalue()
                r = dict(name=n, archive=n+".tar.gz", archive_bytes=len(data),
                         archive_sha256=hashlib.sha256(data).hexdigest(), resolved_commit=n)
                self.records[n] = r
                z.writestr("upstream-snapshots/"+r["archive"], data)
        old = self.ws / "upstream/old"
        old.mkdir()
        (old / "keep.txt").write_text("unchanged")
        self.setup = self.ws / "setup.json"
        self.inventory = self.ws / "upstream/sources.json"
        self.setup.write_text(json.dumps(dict(schema=1, status="provisioned_not_qualified",
            environment={"AGENTMESH_SRC": "/old", "AGENTMESH_PIPELINE_SRC": str(self.ws/"pipeline"),
                "AGENTMESH_CONSTRUCTION_SRC": str(self.ws/"construction"),
                "AGENTMESH_UPSTREAM_SRC": str(self.ws/"upstream")},
            native_requested=False, uv_requested=False, additional_source_toolkits=["old"],
            verified_source_members=["old.tar.gz"])))
        self.inventory.write_text(json.dumps([self.records["old"]]))
        self.patchers = [patch.object(m, "registry", return_value=self.records) for m in (ex, ac)]
        for p in self.patchers:
            p.start()
            self.addCleanup(p.stop)

    def snapshot(self):
        return {str(p.relative_to(self.ws)): p.read_bytes()
                for p in self.ws.rglob("*") if p.is_file()}

    def extend(self, *names):
        return ex.extend(self.archive, self.ws, names)

    def test_add_and_repeat(self):
        before = self.snapshot()
        r = self.extend("old", "new", "other", "new")
        self.assertEqual(r["added"], ["new", "other"])
        self.assertEqual(r["already_provisioned"], ["old"])
        self.assertFalse(r["execution_qualified"])
        self.assertEqual(json.loads(self.setup.read_text())["additional_source_toolkits"], ["old", "new", "other"])
        self.assertEqual((self.ws/"upstream/new/pkg/file.txt").read_text(), "new")
        self.assertEqual(before["upstream/old/keep.txt"], self.snapshot()["upstream/old/keep.txt"])
        current = self.snapshot()
        self.assertEqual(self.extend("new")["added"], [])
        self.assertEqual(current, self.snapshot())

    def test_bad_digest_is_nonmutating(self):
        self.records["other"]["archive_sha256"] = "0"*64
        before = self.snapshot()
        with self.assertRaises(ValueError):
            self.extend("new", "other")
        self.assertEqual(before, self.snapshot())
        self.assertFalse((self.ws/"upstream/new").exists())

    def test_conflict_is_nonmutating(self):
        (self.ws/"upstream/new").mkdir()
        before = self.snapshot()
        with self.assertRaises(FileExistsError):
            self.extend("new")
        self.assertEqual(before, self.snapshot())

    def test_stale_pin_is_nonmutating(self):
        self.records["old"]["archive_sha256"] = "0"*64
        before = self.snapshot()
        with self.assertRaisesRegex(ValueError, "pin differs"):
            self.extend("new")
        self.assertEqual(before, self.snapshot())

    def test_inventory_disagreement(self):
        self.inventory.write_text("[]")
        before = self.snapshot()
        with self.assertRaisesRegex(ValueError, "Inconsistent"):
            self.extend("new")
        self.assertEqual(before, self.snapshot())

    def test_lock_rejects_second_writer(self):
        (self.ws/".extend-lock").mkdir()
        with self.assertRaises(FileExistsError):
            self.extend("new")
        self.assertTrue((self.ws/".extend-lock").is_dir())

    def test_receipt_write_failure_rolls_back(self):
        real = ex._replace_json
        before = self.snapshot()
        def fail_second(path, content):
            if path == self.setup:
                raise OSError("fixture write failure")
            real(path, content)
        with patch.object(ex, "_replace_json", side_effect=fail_second):
            with self.assertRaises(OSError):
                self.extend("new", "other")
        self.assertEqual(before, self.snapshot())
        self.assertFalse((self.ws/"upstream/new").exists())
        self.assertFalse((self.ws/".extend-lock").exists())

    def test_incomplete_recorded_source(self):
        (self.ws/"upstream/old/keep.txt").unlink()
        before = self.snapshot()
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            self.extend("new")
        self.assertEqual(before, self.snapshot())


if __name__ == "__main__":
    unittest.main()

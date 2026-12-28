"""Source collection controls: actual local Git operations, no external network."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import collect_sources as c
import acquire_sources as a


class CollectTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="collect sources ")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.repo = self.root / "local repo"
        self.repo.mkdir()
        self.git("init", "-q")
        (self.repo / "file.txt").write_text("pinned contents\n")
        self.git("add", "file.txt")
        self.git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                 "commit", "-qm", "First")
        commit = self.git("rev-parse", "HEAD").decode().strip()
        self.raw = self.git("-c", "tar.umask=0002", "archive", "--format=tar.gz",
                            "-6", "--prefix=fixture/", commit)
        self.row = dict(name="fixture", upstream=self.repo.as_uri(), resolved_commit=commit,
                        archive="fixture.tar.gz", archive_bytes=len(self.raw),
                        archive_sha256=hashlib.sha256(self.raw).hexdigest())
        (self.repo / "file.txt").write_text("later commit\n")
        self.git("add", "file.txt")
        self.git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                 "commit", "-qm", "Second")
        (self.repo / "file.txt").write_text("dirty working tree\n")
        self.records = {"fixture": self.row}
        for m in (a, c):
            p = patch.object(m, "registry", return_value=self.records)
            p.start()
            self.addCleanup(p.stop)
        self.out = self.root / "acquisition.zip"
        self.cache = self.root / "cache"

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.repo)

    def collect(self, **kwargs):
        return c.collect(self.out, profile="selected", names=["fixture"], **kwargs)

    def assert_exact(self):
        self.assertEqual(a.verify(self.out, ["fixture"]), ["fixture"])
        with ZipFile(self.out) as z:
            self.assertEqual(z.read("upstream-snapshots/fixture.tar.gz"), self.raw)

    def test_local_commit_not_head_or_dirty_tree(self):
        r = self.collect(local={"fixture": self.repo}, cache=self.cache)
        self.assertEqual(r["sources"], {"fixture": "local_git"})
        self.assertFalse(r["execution_qualified"])
        self.assert_exact()
        self.assertEqual((self.cache / self.row["archive"]).read_bytes(), self.raw)
        self.assertEqual((self.repo / "file.txt").read_text(), "dirty working tree\n")
        self.out.unlink()
        r = self.collect(cache=self.cache)
        self.assertEqual(r["sources"], {"fixture": "verified_cache"})
        self.assert_exact()

    def test_fetch_exact_commit_from_local_remote(self):
        r = self.collect(fetch=True)
        self.assertEqual(r["sources"], {"fixture": "upstream_git"})
        self.assert_exact()

    def test_offline_missing_does_not_publish(self):
        with self.assertRaises(FileNotFoundError):
            self.collect()
        self.assertFalse(self.out.exists())

    def test_bad_cache_fails_closed(self):
        self.cache.mkdir()
        path = self.cache / self.row["archive"]
        path.write_bytes(b"wrong")
        with self.assertRaisesRegex(ValueError, "pinned bytes"):
            self.collect(cache=self.cache, local={"fixture": self.repo})
        self.assertEqual(path.read_bytes(), b"wrong")
        self.assertFalse(self.out.exists())

    def test_different_archive_bytes_fail_closed(self):
        self.row["archive_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "pinned bytes"):
            self.collect(local={"fixture": self.repo})
        self.assertFalse(self.out.exists())

    def test_existing_output_not_replaced(self):
        self.out.write_bytes(b"preserve")
        with self.assertRaises(FileExistsError):
            self.collect(local={"fixture": self.repo})
        self.assertEqual(self.out.read_bytes(), b"preserve")

    def test_unselected_local_and_invalid_selection(self):
        with self.assertRaises(ValueError):
            self.collect(local={"unknown": self.repo})
        with self.assertRaises(ValueError):
            c.selection(self.records, "selected", ["unknown"])
        with self.assertRaises(ValueError):
            c.selection(self.records, "selected", [])
        self.assertFalse(self.out.exists())

    def test_parse_overrides(self):
        self.assertEqual(c.parse_local(["fixture=/a path=with equals"]), {"fixture": "/a path=with equals"})
        for bad in (["bad"], ["=path"], ["fixture="], ["fixture=x", "fixture=y"]):
            with self.assertRaises(ValueError):
                c.parse_local(bad)


if __name__ == "__main__":
    unittest.main()

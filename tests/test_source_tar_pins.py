"""Source acquisition accepts recompression, not changed tar contents."""
import gzip
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import acquisition as a
import acquire_sources as sources
import collect_sources as collector


class SourceTarPins(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.repo = self.root / "repo"
        self.repo.mkdir()
        self.git("init", "-q")
        (self.repo / "example.txt").write_text("pinned source\n")
        self.git("add", "example.txt")
        self.git("-c", "user.name=Fixture", "-c", "user.email=test@example.invalid",
                 "commit", "-qm", "Pinned commit")
        commit = self.git("rev-parse", "HEAD").decode().strip()
        self.tar = self.git("-c", "tar.umask=0002", "archive", "--format=tar",
                            "--prefix=fixture/", commit)
        self.raw = gzip.compress(self.tar, compresslevel=1, mtime=42)
        self.other = gzip.compress(self.tar, compresslevel=9, mtime=17)
        self.row = dict(name="fixture", archive="fixture.tar.gz", upstream=self.repo.as_uri(),
                        resolved_commit=commit, archive_bytes=len(self.raw),
                        archive_sha256=hashlib.sha256(self.raw).hexdigest(),
                        archive_tar_bytes=len(self.tar),
                        archive_tar_sha256=hashlib.sha256(self.tar).hexdigest())
        for module in (sources, collector):
            patcher = patch.object(module, "registry", return_value={"fixture": self.row})
            patcher.start()
            self.addCleanup(patcher.stop)

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.repo)

    def test_original_and_recompressed(self):
        self.assertNotEqual(self.raw, self.other)
        for raw in (self.raw, self.other):
            self.assertEqual(a.verify_source(raw, self.row), raw)

    def test_git_fetch_ignores_compressor_not_commit(self):
        (self.repo / "example.txt").write_text("dirty tree")
        out = self.root / "out.zip"
        collector.collect(out, profile="selected", names=["fixture"], fetch=True)
        with ZipFile(out) as z:
            raw = a.read_source(z, self.row)
            self.assertEqual(gzip.decompress(raw), self.tar)
            self.assertNotEqual(raw, self.raw)
        sources.unpack(out, self.root / "unpacked", ["fixture"])
        self.assertEqual((self.root / "unpacked/fixture/fixture/example.txt").read_text(), "pinned source\n")

    def test_cache_recompression(self):
        cache = self.root / "cache"
        cache.mkdir()
        (cache / self.row["archive"]).write_bytes(self.other)
        out = self.root / "cached.zip"
        collector.collect(out, profile="selected", names=["fixture"], cache=cache)
        self.assertEqual(sources.verify(out, ["fixture"]), ["fixture"])

    def test_changed_tar_and_trailing_bytes_rejected(self):
        changed = self.tar.replace(b"pinned source", b"changed data!", 1)
        self.assertEqual(len(changed), len(self.tar))
        for tar in (changed, self.tar + b"\0", self.tar[:-1]):
            with self.subTest(size=len(tar)), self.assertRaises(ValueError):
                a.verify_source(gzip.compress(tar), self.row)

    def test_corrupt_gzip_rejected(self):
        for raw in (self.other[:-1], self.other + b"garbage", b"not gzip"):
            with self.subTest(size=len(raw)), self.assertRaises(ValueError):
                a.verify_source(raw, self.row)

    def test_component_and_binary_policies(self):
        config = self.root / "config"
        config.mkdir()
        (config / "upstream-lock.json").write_text(json.dumps([self.row]))
        f = io.BytesIO()
        with ZipFile(f, "w") as z:
            z.writestr("quarantine/" + self.row["archive"], self.other)
        with ZipFile(f) as z, patch.object(a, "ROOT", self.root):
            self.assertEqual(a.read_locked_source(z, self.row["archive"], self.row["archive_sha256"]), self.other)
            with self.assertRaisesRegex(ValueError, "Inconsistent component"):
                a.read_locked_source(z, self.row["archive"], "0" * 64)
            with self.assertRaisesRegex(ValueError, "Digest mismatch"):
                a.read_pinned(z, self.row["archive"], self.row["archive_sha256"])


if __name__ == "__main__":
    unittest.main()

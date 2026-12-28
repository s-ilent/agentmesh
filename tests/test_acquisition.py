"""Offline archive layout and negative-control tests; no network or Blender."""
import hashlib
import io
from pathlib import Path
import sys
import unittest
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from acquisition import read_pinned


class AcquisitionTests(unittest.TestCase):
    def setUp(self):
        self.name = 'source.tar.gz'
        self.data = b'pinned fixture bytes'
        self.digest = hashlib.sha256(self.data).hexdigest()

    def archive(self, paths):
        buf = io.BytesIO()
        with ZipFile(buf, 'w') as z:
            for name, data in paths:
                z.writestr(name, data)
        return ZipFile(buf)

    def test_layouts(self):
        for prefix in ('quarantine/', 'upstream-snapshots/', ''):
            with self.archive([(prefix + self.name, self.data)]) as z:
                self.assertEqual(read_pinned(z, self.name, self.digest), self.data)

    def test_missing(self):
        with self.archive([]) as z, self.assertRaises(FileNotFoundError):
            read_pinned(z, self.name, self.digest)

    def test_digest(self):
        with self.archive([(self.name, b'wrong')]) as z, self.assertRaises(ValueError):
            read_pinned(z, self.name, self.digest)

    def test_ambiguous(self):
        with self.archive([(self.name, self.data), ('quarantine/' + self.name, self.data)]) as z, self.assertRaises(ValueError):
            read_pinned(z, self.name, self.digest)

    def test_traversal(self):
        with self.archive([]) as z, self.assertRaises(ValueError):
            read_pinned(z, '../' + self.name, self.digest)


if __name__ == '__main__':
    unittest.main()

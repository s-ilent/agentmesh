"""Workspace receipt and launcher regression; no Blender or upstream code required."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from agentmesh.workspace import environment, DIRECTORIES, NATIVE_FILES, UV_FILES


class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="agentmesh workspace ")
        self.addCleanup(self.temp.cleanup)
        self.ws = Path(self.temp.name).resolve()
        self.values = {"AGENTMESH_SRC": "/old/checkout"}
        for key, relative in DIRECTORIES.items():
            p = self.ws / relative
            p.mkdir()
            self.values[key] = str(p)
        self.receipt = dict(schema=1, status="provisioned_not_qualified",
                            environment=self.values, native_requested=False, uv_requested=False)
        self.save()

    def save(self):
        (self.ws / "setup.json").write_text(json.dumps(self.receipt), encoding="utf-8")

    def test_source_and_inherited_paths(self):
        inherited = {"AGENTMESH_SRC": "/stale", "AGENTMESH_BOOLEAN": "/stale",
                     "AGENTMESH_XATLAS": "/stale", "PYTHONPATH": "host-dependencies"}
        result = environment(self.ws, inherited=inherited)
        self.assertEqual(result["AGENTMESH_SRC"], str(ROOT))
        self.assertEqual(result["AGENTMESH_PIPELINE_SRC"], self.values["AGENTMESH_PIPELINE_SRC"])
        self.assertNotIn("AGENTMESH_BOOLEAN", result)
        self.assertNotIn("AGENTMESH_XATLAS", result)
        self.assertEqual(result["PYTHONPATH"], "host-dependencies")
        self.assertEqual(inherited["AGENTMESH_SRC"], "/stale")

    def test_native_and_uv_paths(self):
        self.receipt.update(native_requested=True, uv_requested=True)
        for key, relative in {**NATIVE_FILES, **UV_FILES}.items():
            p = self.ws / relative
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(b"fixture")
            p.chmod(0o755)
            self.values[key] = str(p)
        paths = [self.ws / "uv/wheel", self.ws / "uv/AutoUV-example"]
        for p in paths:
            p.mkdir()
        self.values["PYTHONPATH"] = os.pathsep.join(map(str, paths))
        self.save()
        result = environment(self.ws, inherited={"PYTHONPATH": "host-dependencies"})
        self.assertEqual(result["PYTHONPATH"].split(os.pathsep), [*map(str, paths), "host-dependencies"])
        self.assertEqual(result["AGENTMESH_MESHOPT"], self.values["AGENTMESH_MESHOPT"])

    def test_reject_unknown_variables(self):
        self.values["LD_PRELOAD"] = "/untrusted.so"
        self.save()
        with self.assertRaises(ValueError):
            environment(self.ws)

    def test_reject_stale_path(self):
        self.values["AGENTMESH_PIPELINE_SRC"] = "/old/pipeline"
        self.save()
        with self.assertRaisesRegex(ValueError, "Stale"):
            environment(self.ws)

    def test_reject_missing_directory(self):
        (self.ws / "pipeline").rmdir()
        with self.assertRaises(FileNotFoundError):
            environment(self.ws)

    def test_reject_symlink_escape(self):
        p = self.ws / "pipeline"
        p.rmdir()
        with tempfile.TemporaryDirectory() as outside:
            try:
                p.symlink_to(outside, target_is_directory=True)
            except OSError:
                self.skipTest("Symlink creation unavailable")
            with self.assertRaisesRegex(ValueError, "escapes"):
                environment(self.ws)

    def test_reject_flag_mismatch(self):
        self.receipt["native_requested"] = True
        self.save()
        with self.assertRaisesRegex(ValueError, "flags"):
            environment(self.ws)

    def test_exec_preserves_arguments_and_exit_code(self):
        marker = self.ws / "not a shell command"
        arg = f"; touch '{marker}'"
        cmd = [sys.executable, str(ROOT / "am.py"), "--workspace", str(self.ws),
               "exec", sys.executable, "-c",
               "import os,sys;print(os.environ['AGENTMESH_PIPELINE_SRC']);print(sys.argv[1]);sys.exit(7)", arg]
        p = subprocess.run(cmd, cwd=self.ws, capture_output=True, text=True)
        self.assertEqual(p.returncode, 7, p.stderr)
        self.assertEqual(p.stdout.splitlines()[-2:], [self.values["AGENTMESH_PIPELINE_SRC"], arg])
        self.assertFalse(marker.exists())

    def test_reject_invalid_receipt_status(self):
        self.receipt["status"] = "qualified"
        self.save()
        with self.assertRaises(ValueError):
            environment(self.ws)


if __name__ == "__main__":
    unittest.main()

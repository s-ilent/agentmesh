"""Host-side probe orchestration controls, separate from actual toolkit tests."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import probe_toolkits as p


class ProbeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.out = Path(self.tmp.name) / "out"
        self.sources = {n: dict(files_present=False, error="not installed") for n in p.NAMES}
        self.sources["NodeToPython"]["files_present"] = True
        self.sources["OmooNodes"]["files_present"] = True

    def run_probe(self, selected=None, side_effect=None):
        with patch.object(p, "status", return_value=self.sources), patch.object(
            p.subprocess, "run", side_effect=side_effect
        ) as run:
            result = p.run(self.out, "blender", toolkits=selected)
        self.assertEqual(json.loads((self.out / "probe.json").read_text()), result)
        return result, run

    def success(self, cmd, **kwargs):
        dest = Path(cmd[cmd.index("--") + 1])
        name = cmd[-1]
        dest.mkdir()
        (dest / "report.json").write_text(json.dumps({"toolkits": {name: {"checked": True}}}))
        # Isolated Blender configuration is passed to each child.
        self.assertTrue(Path(kwargs["env"]["BLENDER_USER_CONFIG"]).is_dir())
        return subprocess.CompletedProcess(cmd, 0)

    def test_default_skips_missing_and_labels_registration(self):
        r, run = self.run_probe(side_effect=self.success)
        self.assertEqual(run.call_count, 2)
        self.assertTrue(r["all_pass"])
        self.assertEqual(r["passed"], 2)
        self.assertEqual(r["results"]["CurioMesh"]["status"], "skipped_unprovisioned")
        self.assertFalse(r["results"]["NodeToPython"]["execution_qualified"])
        self.assertTrue(r["results"]["NodeToPython"]["registration_checked"])
        self.assertTrue(r["results"]["OmooNodes"]["execution_qualified"])

    def test_missing_explicit_source_fails(self):
        r, run = self.run_probe(["CurioMesh"])
        self.assertFalse(r["all_pass"])
        self.assertEqual(r["results"]["CurioMesh"]["status"], "missing")
        run.assert_not_called()

    def test_continue_after_failure(self):
        def fail_first(cmd, **kwargs):
            if cmd[-1] == "OmooNodes":
                return subprocess.CompletedProcess(cmd, 1)
            return self.success(cmd, **kwargs)
        r, run = self.run_probe(["OmooNodes", "NodeToPython"], fail_first)
        self.assertEqual(run.call_count, 2)
        self.assertFalse(r["all_pass"])
        self.assertEqual(r["results"]["OmooNodes"]["status"], "failed")
        self.assertEqual(r["results"]["NodeToPython"]["status"], "passed")

    def test_missing_artifact_fails(self):
        r, _ = self.run_probe(["OmooNodes"], lambda cmd, **kw: subprocess.CompletedProcess(cmd, 0))
        self.assertFalse(r["all_pass"])
        self.assertIn("missing", r["results"]["OmooNodes"]["error"])

    def test_timeout(self):
        def timeout(cmd, **kwargs):
            raise subprocess.TimeoutExpired(cmd, 1)
        r, _ = self.run_probe(["OmooNodes"], timeout)
        self.assertFalse(r["all_pass"])
        self.assertEqual(r["results"]["OmooNodes"]["exit_code"], -1)

    def test_host_only(self):
        self.sources["LKS_Baker"]["files_present"] = True
        def success(cmd, **kwargs):
            self.assertNotIn("--factory-startup", cmd)
            dest = Path(cmd[-1])
            dest.mkdir()
            (dest / "report.json").write_text('{"checked": true}')
            return subprocess.CompletedProcess(cmd, 0)
        with patch.object(p, "status", return_value=self.sources), patch.object(
            p.subprocess, "run", side_effect=success
        ):
            r = p.run(self.out, toolkits=["LKS_Baker"])
        self.assertTrue(r["all_pass"])

    def test_empty_selection_cannot_pass(self):
        for row in self.sources.values():
            row["files_present"] = False
        r, run = self.run_probe()
        self.assertFalse(r["all_pass"])
        self.assertEqual(r["passed"], 0)
        run.assert_not_called()


if __name__ == "__main__":
    unittest.main()

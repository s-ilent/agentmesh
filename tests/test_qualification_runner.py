"""Host regression for qualification orchestration, not a Blender bake claim."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tools"))
import qualify_agentmesh as q


class QualificationRunnerTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.out=Path(self.tmp.name)/"run"
        self.plan=q.ao_plan(self.out,"blender",[sys.executable])

    def test_plan(self):
        names=[row[0] for row in self.plan]
        self.assertEqual(names,["doctor","test_orm","full-panel-module",
            "full-panel-ao-isolated","full-panel-ao-moving","full-panel-ao-rigid",
            "compare-ao","direct-ao","review-ao"])
        self.assertIn("--require",self.plan[0][1])
        self.assertIn("pipeline",self.plan[0][1])

    def test_success_receipt(self):
        i=0
        def execute(cmd,**kwargs):
            nonlocal i
            for name in self.plan[i][2]:
                p=self.out/name
                p.parent.mkdir(parents=True,exist_ok=True)
                p.write_bytes(b"test artifact")
            i+=1
            return subprocess.CompletedProcess(cmd,0)
        with patch.object(q.subprocess,"run",side_effect=execute):
            r=q.run(self.out,"blender",suite="ao")
        self.assertTrue(r["all_pass"])
        self.assertFalse(r["independent_agent_qualification"])
        self.assertEqual(r["not_run"],[])
        self.assertEqual(len(r["checks"]),9)
        self.assertEqual(json.loads((self.out/"qualification.json").read_text()),r)

    def test_zero_exit_without_artifact_fails(self):
        with patch.object(q.subprocess,"run",return_value=subprocess.CompletedProcess([],0)) as run:
            r=q.run(self.out,"blender",suite="ao")
        self.assertFalse(r["all_pass"])
        self.assertEqual(run.call_count,1)
        self.assertEqual(r["checks"][0]["missing_artifacts"],["doctor.json"])
        self.assertEqual(len(r["not_run"]),8)

    def test_subprocess_failure(self):
        with patch.object(q.subprocess,"run",return_value=subprocess.CompletedProcess([],2)) as run:
            r=q.run(self.out,"blender",suite="ao")
        self.assertFalse(r["all_pass"])
        self.assertEqual(run.call_count,1)
        self.assertEqual(r["checks"][0]["exit_code"],2)
        self.assertEqual(len(r["not_run"]),8)

    def test_timeout_and_launch_error(self):
        for error,code in [(subprocess.TimeoutExpired("blender",1),-1),(FileNotFoundError("missing"),-2)]:
            with self.subTest(code=code), patch.object(q.subprocess,"run",side_effect=error):
                self.out=self.out.with_name("failed"+str(code))
                r=q.run(self.out,"blender",suite="ao",timeout=1)
                self.assertFalse(r["all_pass"])
                self.assertEqual(r["checks"][0]["exit_code"],code)
                self.assertEqual(len(r["not_run"]),8)

    def test_bad_args_and_existing_output(self):
        with self.assertRaises(ValueError):
            q.run(self.out,suite="ao")
        self.assertFalse(self.out.exists())
        with self.assertRaises(ValueError):
            q.run(self.out,"blender",suite="ao",native=True)
        self.assertFalse(self.out.exists())
        self.out.mkdir()
        with self.assertRaises(FileExistsError):
            q.run(self.out,"blender",suite="ao")


if __name__=="__main__":
    unittest.main()

"""Keep public command discovery and the explicit test inventory consistent."""
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import am


class CommandCatalogueTests(unittest.TestCase):
    def test_dispatch_and_help_catalogue_match(self):
        names = [name for _, rows in am.COMMAND_GROUPS for name, _, _ in rows]
        self.assertEqual(len(names), len(set(names)))
        self.assertEqual(set(names), set(am.COMMANDS) | set(am.SPECIALIST_COMMANDS))
        self.assertFalse(set(am.COMMANDS) & set(am.SPECIALIST_COMMANDS))
        for folder, mapping in (("tools", am.COMMANDS),
                                ("specialists", am.SPECIALIST_COMMANDS)):
            for name, path in mapping.items():
                with self.subTest(name=name):
                    self.assertTrue((ROOT / folder / path).is_file())
        run = subprocess.run([sys.executable, "-S", str(ROOT / "am.py"), "--help"],
                             capture_output=True, text=True, check=True)
        for name in names:
            self.assertRegex(run.stdout, rf"(?m)^  {re.escape(name)}\s+\S")

    def test_documented_commands_and_guides(self):
        doc = (ROOT / "docs/COMMANDS.md").read_text()
        rows = re.findall(r"(?m)^\| \x60([^\x60]+)\x60 \|", doc)
        self.assertEqual(len(rows), len(set(rows)))
        self.assertEqual(set(rows), set(am.COMMANDS) | set(am.SPECIALIST_COMMANDS))
        for link in re.findall(r"\]\(([^)#]+\.md)(?:#[^)]*)?\)", doc):
            self.assertTrue((ROOT / "docs" / link).is_file(), link)

    def test_inventory_accounts_for_each_script(self):
        scripts = {p.name for p in (ROOT / "tests").glob("test_*.py")}
        runner = (ROOT / "tools/qualify_agentmesh.py").read_text()
        doc = (ROOT / "docs/TESTS.md").read_text()
        pattern = r"test_[a-zA-Z0-9_]+\.py"
        direct = set(re.findall(pattern, runner)) & scripts
        remaining = set(re.findall(pattern, doc)) & scripts
        self.assertEqual(scripts - direct, remaining - direct)


if __name__ == "__main__":
    unittest.main()

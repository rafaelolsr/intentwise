from __future__ import annotations

import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "skills" / "intentwise" / "scripts" / "contract_stats.py"
sys.path.insert(0, str(SCRIPT.parent))
spec = importlib.util.spec_from_file_location("contract_stats", SCRIPT)
stats = importlib.util.module_from_spec(spec)
spec.loader.exec_module(stats)

TEXT = "# T\n## A\n## B\n- [x] one\n- [ ] two\n- [ ] three\n- [ ] four\n"


class ContractStatsTests(unittest.TestCase):
    def test_count_sections(self):
        self.assertEqual(stats.count_sections(TEXT), 2)
        self.assertEqual(stats.count_sections(""), 0)

    def test_first_checklist_items_respects_limit(self):
        self.assertEqual(stats.first_checklist_items(TEXT, 2), ["one", "two"])
        self.assertEqual(len(stats.first_checklist_items(TEXT)), 3)
        self.assertEqual(stats.first_checklist_items(TEXT, 0), [])
        self.assertEqual(stats.first_checklist_items(TEXT, -1), [])

    def test_completion_ratio(self):
        self.assertEqual(stats.completion_ratio(TEXT), 0.25)
        self.assertEqual(stats.completion_ratio("no checklist here"), 0.0)

    def test_fenced_code_and_uppercase_x(self):
        fenced = "## Real\n```\n## Not a heading\n- [ ] not a task\n```\n- [X] done\n- [ ] open\n"
        self.assertEqual(stats.count_sections(fenced), 1)
        self.assertEqual(stats.first_checklist_items(fenced), ["done", "open"])
        self.assertEqual(stats.completion_ratio(fenced), 0.5)

    def test_other_bullets_tabs_and_malformed_markers(self):
        text = "##\tTabbed\n### Deeper\n* [x] star\n+ [ ] plus\n- [x]nospace\n"
        self.assertEqual(stats.count_sections(text), 1)
        self.assertEqual(stats.first_checklist_items(text), ["star", "plus"])
        self.assertEqual(stats.completion_ratio(text), 0.5)

    def test_read_contract_reports_missing_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            good = Path(tmp) / "c.md"
            good.write_text(TEXT, encoding="utf-8")
            self.assertEqual(stats.read_contract(good), TEXT)
            with self.assertRaises(FileNotFoundError):
                stats.read_contract(Path(tmp) / "missing.md")


if __name__ == "__main__":
    unittest.main()

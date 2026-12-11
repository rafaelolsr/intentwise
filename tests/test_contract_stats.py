from __future__ import annotations

import importlib.util
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "skills" / "intentwise" / "scripts" / "contract_stats.py"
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

    def test_read_contract_reports_missing_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            good = Path(tmp) / "c.md"
            good.write_text(TEXT, encoding="utf-8")
            self.assertEqual(stats.read_contract(good), TEXT)
            with self.assertRaises(FileNotFoundError):
                stats.read_contract(Path(tmp) / "missing.md")


if __name__ == "__main__":
    unittest.main()

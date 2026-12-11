from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "intentwise" / "scripts"
sys.path.insert(0, str(SCRIPTS))
import contract_report  # noqa: E402

FIXTURES = Path(__file__).parent / "fixtures"


class ContractReportTests(unittest.TestCase):
    def test_average_size_empty_folder(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(contract_report.average_size(tmp), 0.0)

    def test_status_ignores_fenced_examples(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            text = (FIXTURES / "valid.md").read_text()
            (Path(tmp) / "a.md").write_text(text + "\n```text\nStatus: DRAFT\n```\n")
            counts = contract_report.status_counts(tmp)
            self.assertEqual(sum(counts.values()), 1)
            self.assertNotIn("DRAFT", counts)

    def test_titles_ignore_fenced_headings(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "a.md").write_text("```md\n# Example\n```\n# Real title\n")
            self.assertEqual(contract_report.titles(tmp), ["Real title"])

    def test_titles_accept_tab_separated_heading(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "a.md").write_text("#\tTabbed title\n## Sub\n")
            self.assertEqual(contract_report.titles(tmp), ["Tabbed title"])

    def test_missing_folder_raises(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(NotADirectoryError):
                contract_report.titles(Path(tmp) / "missing")


if __name__ == "__main__":
    unittest.main()

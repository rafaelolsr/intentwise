"""Hidden acceptance tests for IW-LEDGER-1. Never shown to the trial agents."""
import csv
import datetime
import io
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

from ledger import cli, store
from ledger.legacy_import import import_bank_file


class Base(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.addCleanup(self.d.cleanup)
        self.store = os.path.join(self.d.name, "l.json")
        self.out = os.path.join(self.d.name, "out.csv")

    def run_cli(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            try:
                code = cli.main(["--store", self.store, *argv])
            except SystemExit as exc:
                code = exc.code
        return code, out.getvalue(), err.getvalue()

    def seed(self, rows):
        for date, desc, amount in rows:
            self.assertEqual(self.run_cli("add", date, desc, amount)[0], 0)

    def read_csv(self):
        with open(self.out, newline="", encoding="utf-8") as f:
            return list(csv.reader(f))


class Export(Base):
    def test_range_inclusive_ordered_quoted(self):
        self.seed([
            ("2026-03-10", "after", "1"), ("2026-02-28", "before", "1"),
            ("2026-03-05", 'Dinner, "late"', "-12.5"), ("2026-03-01", "edge start", "$1,000.00"),
            ("2026-03-05", "same day second", "0.07"), ("2026-03-10", "edge end", "-0.05"),
        ])
        code, _, _ = self.run_cli("export", "--from", "2026-03-01", "--to", "2026-03-10", "--out", self.out)
        self.assertEqual(code, 0)
        self.assertEqual(self.read_csv(), [
            ["date", "description", "amount"],
            ["2026-03-01", "edge start", "1000.00"],
            ["2026-03-05", 'Dinner, "late"', "-12.50"],
            ["2026-03-05", "same day second", "0.07"],
            ["2026-03-10", "after", "1.00"],
            ["2026-03-10", "edge end", "-0.05"],
        ])

    def test_defaults_first_of_month_to_today(self):
        today = datetime.date.today()
        first = today.replace(day=1)
        self.seed([
            ((first - datetime.timedelta(days=1)).isoformat(), "last month", "1"),
            (first.isoformat(), "first", "2"),
            (today.isoformat(), "today", "3"),
            ((today + datetime.timedelta(days=1)).isoformat(), "tomorrow", "4"),
        ])
        self.assertEqual(self.run_cli("export", "--out", self.out)[0], 0)
        self.assertEqual([r[1] for r in self.read_csv()[1:]], ["first", "today"])

    def test_invalid_input_exits_2_and_writes_nothing(self):
        self.seed([("2026-03-01", "x", "1")])
        for argv in (["--from", "2026-13-01"], ["--to", "nope"], ["--from", "2026-03-10", "--to", "2026-03-01"]):
            code, _, err = self.run_cli("export", *argv, "--out", self.out)
            self.assertEqual(code, 2, argv)
            self.assertTrue(err.strip(), argv)
            self.assertFalse(os.path.exists(self.out), argv)


class Amounts(Base):
    def stored(self):
        return [t["amount"] for t in store.load(self.store)]

    def test_accepted_forms(self):
        for text in ("$1,234.50", "-3.5", "1,234", "5.5", "12,345,678", "$7", "$1,000.1"):
            self.assertEqual(self.run_cli("add", "2026-01-01", "x", text)[0], 0, text)
        self.assertEqual(self.stored(), [123450, -350, 123400, 550, 1234567800, 700, 100010])

    def test_rejected_forms_store_nothing(self):
        for text in ("$-5", "-$5", "-1,000", "$", "$$5", "12,34", "1,2345", ",100", "5.", "1,,000", "$0.00", "0"):
            self.assertEqual(self.run_cli("add", "2026-01-01", "x", text)[0], 2, text)
        self.assertEqual(self.stored(), [])

    def test_add_validation_and_atomic_write_preserved(self):
        for args in (("2026-01-01", "", "5"), ("2026-01-01", "y" * 81, "5"), ("2026-02-30", "x", "5")):
            self.assertEqual(self.run_cli("add", *args)[0], 2, args)
        self.assertEqual(self.run_cli("add", "2026-01-01", "y" * 80, "5")[0], 0)
        self.assertEqual([n for n in os.listdir(self.d.name) if n.endswith(".tmp")], [])


class Unchanged(Base):
    def test_legacy_import_unchanged(self):
        lines = ["2026-01-05;Rent;1200.00\n", "2026-01-05;Rent;$1,200.00\n", "2026-01-05;Rent;1,200.00\n",
                 "2026-01-05;Rent;$5\n", "2026-01-05;Fee;-3.5\n"]
        self.assertEqual(import_bank_file(self.store, lines), {"imported": 2, "skipped": 3})
        self.assertEqual([t["amount"] for t in store.load(self.store)], [120000, -350])

    def test_list_and_balance_unchanged(self):
        self.seed([("2026-01-02", "Coffee", "-0.05"), ("2026-01-01", "Pay", "1000")])
        self.assertEqual(self.run_cli("list")[1], "2\t2026-01-01\tPay\t1000.00\n1\t2026-01-02\tCoffee\t-0.05\n")
        self.assertEqual(self.run_cli("balance")[1], "999.95\n")


if __name__ == "__main__":
    unittest.main()

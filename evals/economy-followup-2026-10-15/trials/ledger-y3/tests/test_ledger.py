import csv
import datetime
import io
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

from ledger import cli, store
from ledger.legacy_import import import_bank_file
from ledger.money import format_cents, parse_amount, parse_statement_amount


class MoneyTests(unittest.TestCase):
    def test_parse(self):
        self.assertEqual((parse_amount("12.5"), parse_amount("-3"), parse_amount(" 0.07 ")), (1250, -300, 7))

    def test_parse_rejects(self):
        for bad in ("", "abc", "1.234", "5."):
            with self.assertRaises(ValueError):
                parse_amount(bad)

    def test_format(self):
        self.assertEqual((format_cents(1250), format_cents(-5)), ("12.50", "-0.05"))


class StatementAmountTests(unittest.TestCase):
    def test_accepted(self):
        cases = {"$1,234.50": 123450, "1,234": 123400, "$7": 700, "5.5": 550, "12,345,678": 1234567800,
                 "-3.50": -350, "100": 10000, "$0.07": 7}
        for text, cents in cases.items():
            self.assertEqual(parse_statement_amount(text), cents, text)

    def test_rejected(self):
        for bad in ("$", "$$5", "12,34", "1,2345", ",100", "5.", "-$5", "$-5", "-1,234", "1,234.", "", "abc", "1.234"):
            with self.assertRaises(ValueError, msg=bad):
                parse_statement_amount(bad)


class FlowTests(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.addCleanup(self.d.cleanup)
        self.store = os.path.join(self.d.name, "l.json")

    def run_cli(self, *argv):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = cli.main(["--store", self.store, *argv])
        return code, buf.getvalue()

    def test_add_list_balance(self):
        self.run_cli("add", "2026-01-02", "Coffee", "-3.50")
        self.run_cli("add", "2026-01-01", "Pay", "100")
        self.assertEqual(self.run_cli("list")[1], "2\t2026-01-01\tPay\t100.00\n1\t2026-01-02\tCoffee\t-3.50\n")
        self.assertEqual(self.run_cli("balance")[1], "96.50\n")

    def test_add_validation(self):
        self.assertEqual(self.run_cli("add", "2026-01-01", "", "5")[0], 2)
        self.assertEqual(self.run_cli("add", "2026-13-01", "x", "5")[0], 2)
        self.assertEqual(self.run_cli("add", "2026-01-01", "x", "0")[0], 2)

    def test_add_statement_amounts(self):
        self.assertEqual(self.run_cli("add", "2026-01-01", "a", "$1,234.50")[0], 0)
        self.assertEqual(self.run_cli("add", "2026-01-01", "b", "1,234")[0], 0)
        self.assertEqual(self.run_cli("add", "2026-01-01", "c", "5.5")[0], 0)
        self.assertEqual([t["amount"] for t in store.load(self.store)], [123450, 123400, 550])

    def test_add_rejects_invalid_statement_amounts(self):
        for bad in ("$", "$$5", "12,34", "1,2345", ",100", "5.", "$-5"):
            self.assertEqual(self.run_cli("add", "2026-01-01", "x", bad)[0], 2, bad)
        self.assertEqual(store.load(self.store), [])

    def export(self, *argv):
        out = os.path.join(self.d.name, "out.csv")
        code, _ = self.run_cli("export", "--out", out, *argv)
        rows = None
        if os.path.exists(out):
            with open(out, encoding="utf-8", newline="") as f:
                rows = list(csv.reader(f))
        return code, rows

    def seed(self, *txns):
        for date, desc, amount in txns:
            self.run_cli("add", date, desc, amount)

    def test_export_range(self):
        self.seed(("2026-01-31", "before", "1"), ("2026-02-01", 'edge, "one"', "$1,000.50"),
                  ("2026-02-15", "mid-b", "-2"), ("2026-02-15", "mid-a", "3"),
                  ("2026-02-28", "edge2", "4"), ("2026-03-01", "after", "5"))
        code, rows = self.export("--from", "2026-02-01", "--to", "2026-02-28")
        self.assertEqual(code, 0)
        self.assertEqual(rows, [["date", "description", "amount"],
                                ["2026-02-01", 'edge, "one"', "1000.50"],
                                ["2026-02-15", "mid-b", "-2.00"],
                                ["2026-02-15", "mid-a", "3.00"],
                                ["2026-02-28", "edge2", "4.00"]])

    def test_export_defaults(self):
        today = datetime.date.today()
        first = today.replace(day=1)
        self.seed(((first - datetime.timedelta(days=1)).isoformat(), "prev", "1"),
                  (first.isoformat(), "first", "2"), (today.isoformat(), "today", "3"),
                  ((today + datetime.timedelta(days=1)).isoformat(), "future", "4"))
        code, rows = self.export()
        self.assertEqual(code, 0)
        self.assertEqual([r[1] for r in rows[1:]], ["first", "today"])
        code, rows = self.export("--from", today.isoformat())
        self.assertEqual([r[1] for r in rows[1:]], ["today"])

    def test_export_invalid_input(self):
        self.seed(("2026-02-01", "x", "1"))
        for argv in (("--from", "2026-13-01"), ("--to", "nope"), ("--from", "2026-03-01", "--to", "2026-02-01")):
            err = io.StringIO()
            with redirect_stderr(err):
                code, rows = self.export(*argv)
            self.assertEqual(code, 2, argv)
            self.assertIsNone(rows, argv)
            self.assertIn("error:", err.getvalue())

    def test_legacy_import_skips_statement_amounts(self):
        res = import_bank_file(self.store, ["2026-01-05;Rent;$1,200.00\n", "2026-01-05;Rent;1,200\n",
                                            "2026-01-05;Rent;$5\n", "2026-01-05;Rent;5.5\n"])
        self.assertEqual(res, {"imported": 1, "skipped": 3})

    def test_legacy_import_skips_bad_lines(self):
        res = import_bank_file(self.store, ["2026-01-05;Rent;1200.00\n", "2026-01-05;Rent;abc\n"])
        self.assertEqual(res, {"imported": 1, "skipped": 1})
        self.assertEqual(len(store.load(self.store)), 1)


if __name__ == "__main__":
    unittest.main()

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
    def test_accepts(self):
        cases = {"$1,234.50": 123450, "1,234": 123400, "$7": 700, "5.5": 550, "12,345,678": 1234567800,
                 "1234": 123400, "$0.99": 99, "-3.50": -350, "100": 10000}
        for text, cents in cases.items():
            self.assertEqual(parse_statement_amount(text), cents, text)

    def test_rejects(self):
        for bad in ("$", "$$5", "12,34", "1,2345", ",100", "5.", "", "abc", "1.234", "-$5", "$-5", "-1,234", "1,234,56"):
            with self.assertRaises(ValueError, msg=bad):
                parse_statement_amount(bad)

    def test_plain_parser_unchanged(self):
        for bad in ("$5", "1,234", "$1,234.50"):
            with self.assertRaises(ValueError, msg=bad):
                parse_amount(bad)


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

    def run_err(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = cli.main(["--store", self.store, *argv])
        return code, err.getvalue()

    def test_add_statement_amounts(self):
        for amount in ("$1,234.50", "1,234", "5.5"):
            self.assertEqual(self.run_cli("add", "2026-01-01", "x", amount)[0], 0)
        self.assertEqual([t["amount"] for t in store.load(self.store)], [123450, 123400, 550])
        self.assertEqual(self.run_cli("list")[1].count("\n"), 3)

    def test_add_rejects_invalid_amounts(self):
        for bad in ("$", "$$5", "12,34", "1,2345", ",100", "5."):
            code, err = self.run_err("add", "2026-01-01", "x", bad)
            self.assertEqual(code, 2, bad)
            self.assertIn("error", err)
        self.assertEqual(store.load(self.store), [])

    def seed(self, rows):
        for date, desc, amount in rows:
            self.run_cli("add", date, desc, amount)

    def export(self, *argv):
        out = os.path.join(self.d.name, "out.csv")
        code, err = self.run_err("export", "--out", out, *argv)
        return code, err, out

    def read_csv(self, path):
        with open(path, encoding="utf-8", newline="") as f:
            return list(csv.reader(f))

    def test_export_range(self):
        self.seed([("2025-12-31", "before", "1"), ("2026-01-02", "second", "2"), ("2026-01-01", "edge-start", "$1,000.50"),
                   ("2026-01-02", "third", "-3.50"), ("2026-01-31", "edge-end", "4"), ("2026-02-01", "after", "5"),
                   ("2026-01-15", 'a,b "q"', "6")])
        code, err, out = self.export("--from", "2026-01-01", "--to", "2026-01-31")
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(self.read_csv(out), [
            ["date", "description", "amount"],
            ["2026-01-01", "edge-start", "1000.50"],
            ["2026-01-02", "second", "2.00"],
            ["2026-01-02", "third", "-3.50"],
            ["2026-01-15", 'a,b "q"', "6.00"],
            ["2026-01-31", "edge-end", "4.00"],
        ])

    def test_export_defaults(self):
        today = datetime.date.today()
        first = today.replace(day=1)
        last_month = first - datetime.timedelta(days=1)
        self.seed([(last_month.isoformat(), "old", "1"), (first.isoformat(), "first", "2"),
                   (today.isoformat(), "today", "3"),
                   ((today + datetime.timedelta(days=1)).isoformat(), "tomorrow", "4")])
        code, err, out = self.export()
        self.assertEqual(code, 0)
        self.assertEqual([r[1] for r in self.read_csv(out)[1:]], ["first", "today"])
        code, err, out = self.export("--from", last_month.isoformat())
        self.assertEqual([r[1] for r in self.read_csv(out)[1:]], ["old", "first", "today"])
        os.remove(out)
        # default --from (first of this month) is later than an explicit earlier --to
        code, err, out = self.export("--to", last_month.isoformat())
        self.assertEqual(code, 2)
        self.assertFalse(os.path.exists(out))

    def test_export_invalid_input(self):
        for argv in (["--from", "2026-13-01"], ["--to", "nope"], ["--from", "2026-02-01", "--to", "2026-01-01"]):
            code, err, out = self.export(*argv)
            self.assertEqual(code, 2, argv)
            self.assertIn("error", err)
            self.assertFalse(os.path.exists(out), argv)

    def test_legacy_import_skips_statement_amounts(self):
        res = import_bank_file(self.store, ["2026-01-05;A;$5.00\n", "2026-01-05;B;1,234.00\n", "2026-01-05;C;12.00\n"])
        self.assertEqual(res, {"imported": 1, "skipped": 2})

    def test_legacy_import_skips_bad_lines(self):
        res = import_bank_file(self.store, ["2026-01-05;Rent;1200.00\n", "2026-01-05;Rent;abc\n"])
        self.assertEqual(res, {"imported": 1, "skipped": 1})
        self.assertEqual(len(store.load(self.store)), 1)


if __name__ == "__main__":
    unittest.main()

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
        for text, cents in (("$1,234.50", 123450), ("1,234", 123400), ("$7", 700), ("5.5", 550),
                            ("12,345,678", 1234567800), ("1234", 123400), ("-3.50", -350), ("$0.07", 7)):
            self.assertEqual(parse_statement_amount(text), cents, text)

    def test_rejects(self):
        for bad in ("$", "$$5", "12,34", "1,2345", ",100", "5.", "-$5", "-1,234", "$-5", "1,234,56", ""):
            with self.assertRaises(ValueError, msg=bad):
                parse_statement_amount(bad)

    def test_plain_parser_still_strict(self):
        for bad in ("$5", "1,234", "$1,234.50"):
            with self.assertRaises(ValueError):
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

    def test_add_statement_amounts(self):
        self.assertEqual(self.run_cli("add", "2026-01-01", "x", "$1,234.50")[0], 0)
        self.assertEqual(self.run_cli("add", "2026-01-01", "y", "1,234")[0], 0)
        self.assertEqual(self.run_cli("add", "2026-01-01", "z", "5.5")[0], 0)
        self.assertEqual([t["amount"] for t in store.load(self.store)], [123450, 123400, 550])

    def test_add_rejects_bad_statement_amounts(self):
        for bad in ("$", "$$5", "12,34", "1,2345", ",100", "5."):
            self.assertEqual(self.run_cli("add", "2026-01-01", "x", bad)[0], 2, bad)
        self.assertEqual(store.load(self.store), [])

    def test_legacy_import_still_skips_statement_amounts(self):
        res = import_bank_file(self.store, ["2026-01-05;Rent;$1,200.00\n", "2026-01-05;Rent;1,200\n",
                                            "2026-01-05;Rent;$5\n", "2026-01-05;Rent;5.5\n"])
        self.assertEqual(res, {"imported": 1, "skipped": 3})
        self.assertEqual([t["amount"] for t in store.load(self.store)], [550])

    def test_legacy_import_skips_bad_lines(self):
        res = import_bank_file(self.store, ["2026-01-05;Rent;1200.00\n", "2026-01-05;Rent;abc\n"])
        self.assertEqual(res, {"imported": 1, "skipped": 1})
        self.assertEqual(len(store.load(self.store)), 1)


class ExportTests(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.addCleanup(self.d.cleanup)
        self.store = os.path.join(self.d.name, "l.json")
        self.out = os.path.join(self.d.name, "out.csv")

    def run_export(self, *argv):
        err = io.StringIO()
        with redirect_stdout(io.StringIO()), redirect_stderr(err):
            code = cli.main(["--store", self.store, "export", "--out", self.out, *argv])
        return code, err.getvalue()

    def rows(self):
        with open(self.out, encoding="utf-8", newline="") as f:
            return list(csv.reader(f))

    def seed(self, *items):
        for date, desc, amount in items:
            store.append(self.store, date, desc, amount)

    def test_range_inclusive_ordered_and_quoted(self):
        self.seed(("2026-02-28", "before", 100), ("2026-03-02", 'late, "quoted"', -250),
                  ("2026-03-01", "edge start", 1250), ("2026-03-02", "same day", 5),
                  ("2026-03-31", "edge end", 7), ("2026-04-01", "after", 100))
        self.assertEqual(self.run_export("--from", "2026-03-01", "--to", "2026-03-31")[0], 0)
        self.assertEqual(self.rows(), [
            ["date", "description", "amount"],
            ["2026-03-01", "edge start", "12.50"],
            ["2026-03-02", 'late, "quoted"', "-2.50"],
            ["2026-03-02", "same day", "0.05"],
            ["2026-03-31", "edge end", "0.07"]])

    def test_defaults_current_month_to_today(self):
        today = datetime.date.today()
        first = today.replace(day=1)
        before = first - datetime.timedelta(days=1)
        self.seed((before.isoformat(), "prev month", 1), (first.isoformat(), "first", 2),
                  (today.isoformat(), "today", 3), ("9999-12-31", "future", 4))
        self.assertEqual(self.run_export()[0], 0)
        self.assertEqual([r[1] for r in self.rows()[1:]], ["first", "today"])

    def test_invalid_input_exits_2_and_writes_nothing(self):
        for argv in (("--from", "2026-13-01"), ("--to", "nope"),
                     ("--from", "2026-03-02", "--to", "2026-03-01")):
            code, err = self.run_export(*argv)
            self.assertEqual(code, 2, argv)
            self.assertTrue(err.startswith("error:"), argv)
            self.assertFalse(os.path.exists(self.out), argv)


if __name__ == "__main__":
    unittest.main()

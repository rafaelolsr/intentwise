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
                 "999,999.99": 99999999, "-3.50": -350, "100": 10000, " $1,000 ": 100000}
        for text, cents in cases.items():
            self.assertEqual(parse_statement_amount(text), cents, text)

    def test_rejects(self):
        for bad in ("", "$", "$$5", "12,34", "1,2345", ",100", "5.", "1,234,56", "$1,23.4.5", "-$5", "$-5",
                    "-1,234", "1,234.567", "1,,234", "$ 5", "5$"):
            with self.assertRaises(ValueError, msg=bad):
                parse_statement_amount(bad)

    def test_parse_amount_still_plain_only(self):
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

    def test_add_statement_amounts(self):
        for amount in ("$1,234.50", "1,234", "5.5"):
            self.assertEqual(self.run_cli("add", "2026-01-01", "x", amount)[0], 0)
        self.assertEqual([t["amount"] for t in store.load(self.store)], [123450, 123400, 550])
        self.assertEqual(self.run_cli("balance")[1], "2474.00\n")

    def test_add_rejects_bad_amounts_and_stores_nothing(self):
        for bad in ("$", "$$5", "12,34", "1,2345", ",100", "5."):
            self.assertEqual(self.run_cli("add", "2026-01-01", "x", bad)[0], 2, bad)
        self.assertFalse(os.path.exists(self.store))

    def seed(self, *rows):
        for date, desc, amount in rows:
            self.run_cli("add", date, desc, amount)

    def export(self, *argv):
        out = os.path.join(self.d.name, "out.csv")
        err = io.StringIO()
        with redirect_stderr(err):
            code, _ = self.run_cli("export", *argv, "--out", out)
        return code, out, err.getvalue()

    def read_csv(self, path):
        with open(path, encoding="utf-8", newline="") as f:
            return list(csv.reader(f))

    def test_export_range_inclusive_ordered_and_quoted(self):
        self.seed(("2026-01-09", "after", "1"), ("2026-01-05", 'late, "quoted"', "2.5"),
                  ("2026-01-02", "early", "-3.50"), ("2026-01-05", "same day second", "$1,000"),
                  ("2026-01-01", "before", "9"), ("2026-01-02", "first edge", "4"))
        code, out, _ = self.export("--from", "2026-01-02", "--to", "2026-01-05")
        self.assertEqual(code, 0)
        self.assertEqual(self.read_csv(out), [
            ["date", "description", "amount"],
            ["2026-01-02", "early", "-3.50"],
            ["2026-01-02", "first edge", "4.00"],
            ["2026-01-05", 'late, "quoted"', "2.50"],
            ["2026-01-05", "same day second", "1000.00"],
        ])

    def test_export_defaults_to_current_month_through_today(self):
        today = datetime.date.today()
        first = today.replace(day=1)
        before = first - datetime.timedelta(days=1)
        self.seed((before.isoformat(), "last month", "1"), (first.isoformat(), "first", "2"),
                  (today.isoformat(), "today", "3"))
        if today.day < 28:
            future = today + datetime.timedelta(days=1)
            self.seed((future.isoformat(), "tomorrow", "4"))
        code, out, _ = self.export()
        self.assertEqual(code, 0)
        self.assertEqual([r[1] for r in self.read_csv(out)[1:]], ["first", "today"])

    def test_export_default_to_with_explicit_from_and_default_from_with_explicit_to(self):
        today = datetime.date.today()
        first = today.replace(day=1)
        self.seed((first.isoformat(), "first", "2"), (today.isoformat(), "today", "3"),
                  ("2000-01-01", "old", "5"))
        _, out, _ = self.export("--from", "2000-01-01")
        self.assertEqual([r[1] for r in self.read_csv(out)[1:]], ["old", "first", "today"])
        _, out2, _ = self.export("--to", first.isoformat())
        self.assertEqual([r[1] for r in self.read_csv(out2)[1:]], ["first"])

    def test_export_invalid_input_exits_2_and_writes_nothing(self):
        self.seed(("2026-01-02", "x", "1"))
        for argv in (("--from", "2026-13-01"), ("--to", "nope"), ("--from", "2026-02-01", "--to", "2026-01-01")):
            code, out, err = self.export(*argv)
            self.assertEqual(code, 2, argv)
            self.assertTrue(err.startswith("error:"), argv)
            self.assertFalse(os.path.exists(out), argv)

    def test_legacy_import_skips_dollar_and_grouped_amounts(self):
        res = import_bank_file(self.store, ["2026-01-05;Rent;$1,200.00\n", "2026-01-05;Rent;1,200\n",
                                            "2026-01-05;Rent;$5\n", "2026-01-05;Rent;5.50\n"])
        self.assertEqual(res, {"imported": 1, "skipped": 3})

    def test_legacy_import_skips_bad_lines(self):
        res = import_bank_file(self.store, ["2026-01-05;Rent;1200.00\n", "2026-01-05;Rent;abc\n"])
        self.assertEqual(res, {"imported": 1, "skipped": 1})
        self.assertEqual(len(store.load(self.store)), 1)


if __name__ == "__main__":
    unittest.main()

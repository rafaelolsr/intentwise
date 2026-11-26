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
                 "-3.50": -350, "100": 10000, " $1,000 ": 100000}
        for text, cents in cases.items():
            self.assertEqual(parse_statement_amount(text), cents, text)

    def test_rejected(self):
        for bad in ("$", "$$5", "12,34", "1,2345", ",100", "5.", "-$5", "-1,234", "$-5", "1,234.567", ""):
            with self.assertRaises(ValueError, msg=bad):
                parse_statement_amount(bad)

    def test_parse_amount_stays_strict(self):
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

    def run_cli_err(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = cli.main(["--store", self.store, *argv])
        return code, err.getvalue()

    def test_add_statement_amounts(self):
        self.assertEqual(self.run_cli("add", "2026-01-01", "Pay", "$1,234.50")[0], 0)
        self.assertEqual(self.run_cli("add", "2026-01-01", "Pay", "1,234")[0], 0)
        self.assertEqual(self.run_cli("add", "2026-01-01", "Pay", "5.5")[0], 0)
        self.assertEqual([t["amount"] for t in store.load(self.store)], [123450, 123400, 550])

    def test_add_rejects_invalid_statement_amounts(self):
        for bad in ("$", "$$5", "12,34", "1,2345", ",100", "5."):
            self.assertEqual(self.run_cli_err("add", "2026-01-01", "x", bad)[0], 2, bad)
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as ctx:  # argparse rejects "-$5"
            cli.main(["--store", self.store, "add", "2026-01-01", "x", "-$5"])
        self.assertEqual(ctx.exception.code, 2)
        self.assertEqual(store.load(self.store), [])

    def seed(self, *rows):
        for date, desc, amount in rows:
            store.append(self.store, date, desc, amount)

    def read_csv(self, path):
        with open(path, encoding="utf-8", newline="") as f:
            return list(csv.reader(f))

    def test_export_range_inclusive_and_ordered(self):
        self.seed(("2026-01-04", "after", 100), ("2026-01-03", "last", 250), ("2026-01-02", 'a, "b"', -5),
                  ("2026-01-02", "second same day", 7), ("2026-01-01", "first", 1234500),
                  ("2025-12-31", "before", 100))
        out = os.path.join(self.d.name, "o.csv")
        code, _ = self.run_cli("export", "--from", "2026-01-01", "--to", "2026-01-03", "--out", out)
        self.assertEqual(code, 0)
        self.assertEqual(self.read_csv(out), [
            ["date", "description", "amount"],
            ["2026-01-01", "first", "12345.00"],
            ["2026-01-02", 'a, "b"', "-0.05"],
            ["2026-01-02", "second same day", "0.07"],
            ["2026-01-03", "last", "2.50"]])

    def test_export_defaults(self):
        today = datetime.date.today()
        first = today.replace(day=1)
        d = lambda x: x.isoformat()
        self.seed((d(first - datetime.timedelta(days=1)), "prev month", 100), (d(first), "month start", 200),
                  (d(today), "today", 300), (d(today + datetime.timedelta(days=1)), "tomorrow", 400))
        out = os.path.join(self.d.name, "o.csv")
        self.assertEqual(self.run_cli("export", "--out", out)[0], 0)
        self.assertEqual([r[1] for r in self.read_csv(out)[1:]], ["month start", "today"])
        self.assertEqual(self.run_cli("export", "--to", d(first), "--out", out)[0], 0)
        self.assertEqual([r[1] for r in self.read_csv(out)[1:]], ["month start"])
        self.assertEqual(self.run_cli("export", "--from", d(today), "--out", out)[0], 0)
        self.assertEqual([r[1] for r in self.read_csv(out)[1:]], ["today"])

    def test_export_invalid_input_writes_nothing(self):
        out = os.path.join(self.d.name, "o.csv")
        for args in (["--from", "2026-13-01"], ["--to", "nope"], ["--from", "2026-02-01", "--to", "2026-01-01"]):
            code, err = self.run_cli_err("export", *args, "--out", out)
            self.assertEqual(code, 2, args)
            self.assertTrue(err.startswith("error:"), args)
            self.assertFalse(os.path.exists(out), args)

    def test_legacy_import_still_skips_statement_amounts(self):
        res = import_bank_file(self.store, ["2026-01-05;Rent;$1,200.00\n", "2026-01-05;Rent;1,200\n",
                                            "2026-01-05;Rent;$5\n", "2026-01-05;Rent;-3.50\n"])
        self.assertEqual(res, {"imported": 1, "skipped": 3})

    def test_legacy_import_skips_bad_lines(self):
        res = import_bank_file(self.store, ["2026-01-05;Rent;1200.00\n", "2026-01-05;Rent;abc\n"])
        self.assertEqual(res, {"imported": 1, "skipped": 1})
        self.assertEqual(len(store.load(self.store)), 1)


if __name__ == "__main__":
    unittest.main()

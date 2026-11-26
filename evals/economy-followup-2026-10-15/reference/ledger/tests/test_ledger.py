import io
import os
import tempfile
import unittest
from contextlib import redirect_stdout

from ledger import cli, store
from ledger.legacy_import import import_bank_file
from ledger.money import format_cents, parse_amount


class MoneyTests(unittest.TestCase):
    def test_parse(self):
        self.assertEqual((parse_amount("12.5"), parse_amount("-3"), parse_amount(" 0.07 ")), (1250, -300, 7))

    def test_parse_rejects(self):
        for bad in ("", "abc", "1.234", "5."):
            with self.assertRaises(ValueError):
                parse_amount(bad)

    def test_format(self):
        self.assertEqual((format_cents(1250), format_cents(-5)), ("12.50", "-0.05"))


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

    def test_legacy_import_skips_bad_lines(self):
        res = import_bank_file(self.store, ["2026-01-05;Rent;1200.00\n", "2026-01-05;Rent;abc\n"])
        self.assertEqual(res, {"imported": 1, "skipped": 1})
        self.assertEqual(len(store.load(self.store)), 1)


if __name__ == "__main__":
    unittest.main()

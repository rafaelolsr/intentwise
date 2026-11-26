import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout

from invtool import cli, store
from invtool.importer import import_lines
from invtool.parse import parse_quantity
from invtool.reconcile import reconcile


class ParseTests(unittest.TestCase):
    def test_plain_integer(self):
        self.assertEqual(parse_quantity(" 42 "), 42)

    def test_rejects_non_digits(self):
        for bad in ("", "-1", "4.5", "abc"):
            with self.assertRaises(ValueError):
                parse_quantity(bad)


class FlowTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.store = os.path.join(self.dir.name, "inv.json")
        self.addCleanup(self.dir.cleanup)

    def test_import_rejects_bad_sku_and_counts(self):
        lines = ["ABC-0001\tBolt\t5\t10\t0.5\n", "bad\tNut\t5\t10\t0.5\n"]
        self.assertEqual(import_lines(self.store, lines), {"imported": 1, "rejected": 1})
        self.assertEqual(list(store.load(self.store)), ["ABC-0001"])

    def test_reconcile_counts_sheet_must_be_plain_integers(self):
        import_lines(self.store, ["ABC-0001\tBolt\t1200\t10\t0.5\n"])
        out = reconcile(self.store, ["ABC-0001\t1200\n", "ABC-0001\t1,200\n", "ABC-0001\t5\n"])
        self.assertEqual(out, {"matched": 1, "mismatched": 1, "unparseable": 1})

    def test_low_stock_stdout(self):
        import_lines(self.store, ["ABC-0002\tNut\t3\t10\t0.1\n", "ABC-0001\tBolt\t50\t10\t0.5\n"])
        buf = io.StringIO()
        with redirect_stdout(buf):
            cli.main(["--store", self.store, "report", "low-stock"])
        self.assertEqual(buf.getvalue(), "ABC-0002\tNut\t3\t10\n")

    def test_valuation_csv(self):
        import_lines(self.store, ["ABC-0001\tBolt\t4\t1\t0.5\n"])
        out = os.path.join(self.dir.name, "v.csv")
        cli.main(["--store", self.store, "report", "valuation", "--out", out])
        with open(out, encoding="utf-8") as f:
            self.assertEqual(f.read().splitlines(), ["sku,name,quantity,value", "ABC-0001,Bolt,4,2.00"])


if __name__ == "__main__":
    unittest.main()

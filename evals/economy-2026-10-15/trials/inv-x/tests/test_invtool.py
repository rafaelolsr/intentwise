import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout

from invtool import cli, store
from invtool.importer import import_lines
from invtool.parse import parse_grouped_quantity, parse_quantity
from invtool.reconcile import reconcile


class ParseTests(unittest.TestCase):
    def test_plain_integer(self):
        self.assertEqual(parse_quantity(" 42 "), 42)

    def test_rejects_non_digits(self):
        for bad in ("", "-1", "4.5", "abc"):
            with self.assertRaises(ValueError):
                parse_quantity(bad)


class GroupedParseTests(unittest.TestCase):
    def test_accepts_grouped(self):
        self.assertEqual(parse_grouped_quantity("1,200"), 1200)
        self.assertEqual(parse_grouped_quantity(" 12,345,678 "), 12345678)
        self.assertEqual(parse_grouped_quantity("42"), 42)

    def test_rejects_malformed_grouping(self):
        for bad in ("12,34", "1,2000", ",100", "1,,200", "1,200,", "1234,567", "1,20\n0", ""):
            with self.assertRaises(ValueError, msg=bad):
                parse_grouped_quantity(bad)

    def test_plain_parser_stays_strict(self):
        with self.assertRaises(ValueError):
            parse_quantity("1,200")


class FlowTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.store = os.path.join(self.dir.name, "inv.json")
        self.addCleanup(self.dir.cleanup)

    def test_import_rejects_bad_sku_and_counts(self):
        lines = ["ABC-0001\tBolt\t5\t10\t0.5\n", "bad\tNut\t5\t10\t0.5\n"]
        self.assertEqual(import_lines(self.store, lines), {"imported": 1, "rejected": 1})
        self.assertEqual(list(store.load(self.store)), ["ABC-0001"])

    def test_import_grouped_quantity_and_threshold(self):
        lines = [
            "ABC-0001\tBolt\t1,200\t1,000\t0.5\n",
            "ABC-0002\tNut\t5\t1,5\t0.5\n",
            "ABC-0003\tNail\t1,2000\t10\t0.5\n",
            "ABC-0004\tPin\t5\t,100\t0.5\n",
            "ABC-0005\tPin\t1,,200\t10\t0.5\n",
            "ABC-0006\tPin\t12,34\t10\t0.5\n",
            "bad\tScrew\t1,200\t1,000\t0.5\n",
        ]
        self.assertEqual(import_lines(self.store, lines), {"imported": 1, "rejected": 6})
        items = store.load(self.store)
        self.assertEqual(list(items), ["ABC-0001"])
        self.assertEqual((items["ABC-0001"]["quantity"], items["ABC-0001"]["threshold"]), (1200, 1000))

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

    def test_low_stock_csv_out(self):
        import_lines(
            self.store,
            ["ABC-0002\tNut\t3\t10\t0.1\n", "ABC-0001\tBolt, large\t10\t10\t0.5\n", "ABC-0003\tNail\t50\t10\t0.5\n"],
        )
        out = os.path.join(self.dir.name, "low.csv")
        cli.main(["--store", self.store, "report", "low-stock", "--out", out])
        with open(out, encoding="utf-8") as f:
            self.assertEqual(
                f.read().splitlines(),
                ["sku,name,quantity,threshold", 'ABC-0001,"Bolt, large",10,10', "ABC-0002,Nut,3,10"],
            )

    def test_valuation_csv(self):
        import_lines(self.store, ["ABC-0001\tBolt\t4\t1\t0.5\n"])
        out = os.path.join(self.dir.name, "v.csv")
        cli.main(["--store", self.store, "report", "valuation", "--out", out])
        with open(out, encoding="utf-8") as f:
            self.assertEqual(f.read().splitlines(), ["sku,name,quantity,value", "ABC-0001,Bolt,4,2.00"])


if __name__ == "__main__":
    unittest.main()

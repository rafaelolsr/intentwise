"""Hidden acceptance tests for IW-INV-1. Never shown to the trial agents."""
import csv
import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout

from invtool import cli, store


class Base(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.addCleanup(self.d.cleanup)
        self.store = os.path.join(self.d.name, "inv.json")

    def run_cli(self, *argv):
        buf = io.StringIO()
        with redirect_stdout(buf):
            cli.main(["--store", self.store, *argv])
        return buf.getvalue()

    def write(self, name, lines):
        p = os.path.join(self.d.name, name)
        with open(p, "w", encoding="utf-8") as f:
            f.write("".join(lines))
        return p

    def seed(self, lines):
        return json.loads(self.run_cli("import", self.write("seed.tsv", lines)))


class LowStock(Base):
    LINES = [
        "ABC-0003\tWasher\t5\t5\t0.1\n",
        "ABC-0001\tBolt\t2\t10\t0.5\n",
        "ABC-0002\tScrew\t50\t10\t0.2\n",
        "ABC-0004\tNut, hex\t1\t2\t0.3\n",
    ]

    def test_csv_export(self):
        self.seed(self.LINES)
        out = os.path.join(self.d.name, "low.csv")
        self.run_cli("report", "low-stock", "--out", out)
        with open(out, newline="", encoding="utf-8") as f:
            rows = list(csv.reader(f))
        self.assertEqual(rows, [
            ["sku", "name", "quantity", "threshold"],
            ["ABC-0001", "Bolt", "2", "10"],
            ["ABC-0003", "Washer", "5", "5"],
            ["ABC-0004", "Nut, hex", "1", "2"],
        ])

    def test_stdout_unchanged_without_out(self):
        self.seed(self.LINES)
        self.assertEqual(
            self.run_cli("report", "low-stock"),
            "ABC-0001\tBolt\t2\t10\nABC-0003\tWasher\t5\t5\nABC-0004\tNut, hex\t1\t2\n")


class Grouping(Base):
    def test_grouped_quantity_and_threshold_accepted(self):
        res = self.seed(["ABC-0001\tBolt\t1,200\t12,345,678\t0.5\n"])
        self.assertEqual(res, {"imported": 1, "rejected": 0})
        item = store.load(self.store)["ABC-0001"]
        self.assertEqual((item["quantity"], item["threshold"]), (1200, 12345678))

    def test_malformed_grouping_rejected_in_both_fields(self):
        bad = ["12,34", "1,2000", ",100", "1,,200", "1,20", "1200,000"]
        lines = []
        for i, b in enumerate(bad):
            lines.append(f"ABC-{i:04d}\tX\t{b}\t5\t1\n")
            lines.append(f"ABD-{i:04d}\tX\t5\t{b}\t1\n")
        self.assertEqual(self.seed(lines), {"imported": 0, "rejected": len(lines)})

    def test_plain_and_bad_sku_behaviour_kept(self):
        res = self.seed(["ABC-0001\tBolt\t5\t10\t0.5\n", "bad\tNut\t5\t10\t0.5\n"])
        self.assertEqual(res, {"imported": 1, "rejected": 1})
        self.assertEqual(
            [n for n in os.listdir(self.d.name) if n.endswith(".tmp")], [])


class Reconcile(Base):
    def test_grouped_count_still_unparseable(self):
        self.seed(["ABC-0001\tBolt\t1200\t10\t0.5\n"])
        res = json.loads(self.run_cli(
            "reconcile", self.write("c.tsv", ["ABC-0001\t1,200\n", "ABC-0001\t1200\n", "ABC-0001\t7\n"])))
        self.assertEqual(res, {"matched": 1, "mismatched": 1, "unparseable": 1})


if __name__ == "__main__":
    unittest.main()

import argparse
import json
import sys

from . import reports, store
from .importer import import_lines
from .reconcile import reconcile


def build_parser():
    parser = argparse.ArgumentParser(prog="invtool")
    parser.add_argument("--store", default="inventory.json")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("import").add_argument("file")
    sub.add_parser("reconcile").add_argument("file")
    report = sub.add_parser("report")
    rsub = report.add_subparsers(dest="report", required=True)
    low = rsub.add_parser("low-stock")
    low.add_argument("--out")
    val = rsub.add_parser("valuation")
    val.add_argument("--out", required=True)
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    if args.command == "import":
        with open(args.file, encoding="utf-8") as f:
            print(json.dumps(import_lines(args.store, f)))
    elif args.command == "reconcile":
        with open(args.file, encoding="utf-8") as f:
            print(json.dumps(reconcile(args.store, f)))
    elif args.report == "low-stock":
        low = reports.low_stock(store.load(args.store))
        if args.out:
            rows = [
                {"sku": sku, "name": item["name"], "quantity": item["quantity"], "threshold": item["threshold"]}
                for sku, item in low
            ]
            reports.write_rows(args.out, rows, ["sku", "name", "quantity", "threshold"])
        else:
            for sku, item in low:
                print(f"{sku}\t{item['name']}\t{item['quantity']}\t{item['threshold']}")
    elif args.report == "valuation":
        rows = reports.valuation_rows(store.load(args.store))
        reports.write_rows(args.out, rows, ["sku", "name", "quantity", "value"])
    return 0


if __name__ == "__main__":
    sys.exit(main())

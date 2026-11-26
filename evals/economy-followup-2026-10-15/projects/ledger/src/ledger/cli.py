import argparse
import datetime
import sys

from . import store
from .money import format_cents, parse_amount


def build_parser():
    parser = argparse.ArgumentParser(prog="ledger")
    parser.add_argument("--store", default="ledger.json")
    sub = parser.add_subparsers(dest="command", required=True)
    add = sub.add_parser("add")
    add.add_argument("date")
    add.add_argument("description")
    add.add_argument("amount")
    sub.add_parser("list")
    sub.add_parser("balance")
    return parser


def _sorted(txns):
    return sorted(txns, key=lambda t: (t["date"], t["id"]))


def main(argv=None):
    args = build_parser().parse_args(argv)
    if args.command == "add":
        try:
            datetime.date.fromisoformat(args.date)
            if not 1 <= len(args.description) <= 80:
                raise ValueError("description must be 1-80 characters")
            cents = parse_amount(args.amount)
            if cents == 0:
                raise ValueError("amount must not be zero")
        except ValueError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        txn = store.append(args.store, args.date, args.description, cents)
        print(f"added {txn['id']}")
    elif args.command == "list":
        for t in _sorted(store.load(args.store)):
            print(f"{t['id']}\t{t['date']}\t{t['description']}\t{format_cents(t['amount'])}")
    elif args.command == "balance":
        print(format_cents(sum(t["amount"] for t in store.load(args.store))))
    return 0


if __name__ == "__main__":
    sys.exit(main())

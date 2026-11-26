"""Import a bank file of `date;description;amount` lines.

Bank files use plain decimals. A '$' or a grouped amount means a column has shifted,
so such lines are skipped and counted rather than guessed at.
"""
import sys

from . import store
from .money import parse_amount


def import_bank_file(store_path, lines):
    imported = skipped = 0
    for line in lines:
        line = line.strip()
        if not line:
            continue
        try:
            date, description, amount = line.split(";")
            cents = parse_amount(amount)
        except ValueError:
            skipped += 1
            continue
        store.append(store_path, date, description, cents)
        imported += 1
    return {"imported": imported, "skipped": skipped}


if __name__ == "__main__":
    with open(sys.argv[2], encoding="utf-8") as f:
        print(import_bank_file(sys.argv[1], f))

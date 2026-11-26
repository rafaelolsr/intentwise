# ledger

Tiny personal ledger. Store is a JSON file (`--store`, default `ledger.json`).

- `add DATE DESCRIPTION AMOUNT` — ISO date, description 1-80 chars, non-zero decimal amount
- `list` — all transactions ordered by date then id
- `balance` — sum of all amounts
- `python -m ledger.legacy_import STORE FILE` — bank-file import (`date;description;amount` lines)

Run tests: `PYTHONPATH=src python3 -m unittest discover -s tests`

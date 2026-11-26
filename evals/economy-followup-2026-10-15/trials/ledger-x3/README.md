# ledger

Tiny personal ledger. Store is a JSON file (`--store`, default `ledger.json`).

- `add DATE DESCRIPTION AMOUNT` — ISO date, description 1-80 chars, non-zero amount: a plain decimal (`-3.50`, `5.5`) or as statements print it (`$1,234.50`, `1,234`)
- `list` — all transactions ordered by date then id
- `export [--from D1] [--to D2] --out FILE` — CSV (`date,description,amount`) of transactions in the date range, inclusive; defaults: first of this month to today
- `balance` — sum of all amounts
- `python -m ledger.legacy_import STORE FILE` — bank-file import (`date;description;amount` lines)

Run tests: `PYTHONPATH=src python3 -m unittest discover -s tests`

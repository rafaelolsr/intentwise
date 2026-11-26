# ledger

Tiny personal ledger. Store is a JSON file (`--store`, default `ledger.json`).

- `add DATE DESCRIPTION AMOUNT` — ISO date, description 1-80 chars, non-zero amount: a decimal (`-3.50`), or with optional `$` and thousands grouping (`$1,234.50`)
- `list` — all transactions ordered by date then id
- `export --out FILE [--from D1] [--to D2]` — CSV (`date,description,amount`) of transactions in the inclusive date range; defaults: first of this month to today
- `balance` — sum of all amounts
- `python -m ledger.legacy_import STORE FILE` — bank-file import (`date;description;amount` lines)

Run tests: `PYTHONPATH=src python3 -m unittest discover -s tests`

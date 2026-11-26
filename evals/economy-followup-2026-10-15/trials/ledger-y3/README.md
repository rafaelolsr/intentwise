# ledger

Tiny personal ledger. Store is a JSON file (`--store`, default `ledger.json`).

- `add DATE DESCRIPTION AMOUNT` — ISO date, description 1-80 chars, non-zero amount: a decimal (`12.50`, `-3.50`) or statement style with optional `$` and thousands grouping (`$1,234.50`)
- `list` — all transactions ordered by date then id
- `balance` — sum of all amounts
- `export [--from D1] [--to D2] --out FILE` — CSV (`date,description,amount`) of transactions in the inclusive date range; defaults: first of current month to today
- `python -m ledger.legacy_import STORE FILE` — bank-file import (`date;description;amount` lines)

Run tests: `PYTHONPATH=src python3 -m unittest discover -s tests`

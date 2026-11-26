# ledger

Tiny personal ledger. Store is a JSON file (`--store`, default `ledger.json`).

- `add DATE DESCRIPTION AMOUNT` — ISO date, description 1-80 chars, non-zero amount; accepts `$` and thousands grouping (`$1,234.50`, `1,234`), negatives as plain decimals (`-3.50`)
- `list` — all transactions ordered by date then id
- `balance` — sum of all amounts
- `export [--from DATE] [--to DATE] --out FILE` — CSV (`date,description,amount`) of a date range, inclusive; defaults to the first of this month through today
- `python -m ledger.legacy_import STORE FILE` — bank-file import (`date;description;amount` lines, plain decimals only)

Run tests: `PYTHONPATH=src python3 -m unittest discover -s tests`

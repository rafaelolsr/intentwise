# ledger

Tiny personal ledger. Store is a JSON file (`--store`, default `ledger.json`).

- `add DATE DESCRIPTION AMOUNT` — ISO date, description 1-80 chars, non-zero amount: a decimal, optionally with `$` and thousands grouping (`$1,234.50`); negatives stay plain (`-3.50`)
- `list` — all transactions ordered by date then id
- `balance` — sum of all amounts
- `export --out FILE [--from D1] [--to D2]` — CSV (`date,description,amount`) of transactions in the inclusive date range; defaults to the first of this month through today
- `python -m ledger.legacy_import STORE FILE` — bank-file import (`date;description;amount` lines, plain decimals only)

Run tests: `PYTHONPATH=src python3 -m unittest discover -s tests`

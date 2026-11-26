---
type: Intentwise Delivery Contract
schema: intentwise/v0.4
format: compact
title: Ledger CSV export and currency-formatted amounts
description: Operators can export a date range of transactions as CSV and enter amounts the way statements print them.
tags: [intentwise, delivery]
timestamp: 2026-10-15T09:00:00Z
---

# Intentwise Delivery Contract

Status: VERIFIED

## Intent

Finance wants to pull a month of transactions into a spreadsheet, and people type amounts the way statements print them (`$1,234.50`).

## Outcome

`ledger export` writes the transactions of a date range as CSV, and `ledger add` accepts amounts with a dollar sign and thousands grouping.

## Constraints

- Amount grammar for `add`: an optional `$`, then digits either plain or grouped in threes (`1,234`, `12,345,678`; a leading group has one to three digits), then optional `.` and one or two decimal digits. So `$1,234.50`, `1,234`, `$7` and `5.5` are valid; `$`, `$$5`, `12,34`, `1,2345`, `,100` and `5.` are not. Negative amounts stay plain decimals as before (`-3.50`); a leading `-` combined with `$` or grouping is not supported.
- Stored amounts remain integer cents; `list` and `balance` output is unchanged.
- Every other command and job behaves exactly as before, including the bank-file import in `legacy_import`.
- Existing protections stay as they are: `add` validation (ISO date, description 1-80 characters, non-zero amount) and atomic store writes.
- No new third-party dependencies.

## Execution

Disposition: CONTINUE

## Acceptance Criteria

### AC01 — Export a date range as CSV

Expected: `ledger --store S export --from D1 --to D2 --out F` writes F as CSV with header `date,description,amount` followed by every transaction whose date is between D1 and D2 inclusive, ordered by date then id. `amount` uses the same decimal rendering as `list`. Descriptions containing commas or quotes are quoted correctly. The command exits 0.
Sources: Intent; Outcome.
Required evidence: L2
Planned verification: Focused test seeding transactions inside, on the edges of, and outside the range and asserting the parsed CSV rows.
Observed evidence: L2
Result: PASS
Evidence: test_export_range_inclusive_ordered_and_quoted seeds rows before, on both edges, inside (two on the same date, inserted out of order) and after the range; parses the CSV and asserts header, exact rows, date-then-id order, `list`-style amounts (-3.50, 4.00, 1000.00), a description with comma and quotes round-tripping, exit code 0. Also smoke-ran the real CLI (`python -m ledger.cli ... export`): rc=0 and correctly quoted output.

### AC02 — Export defaults and invalid input

Expected: Without `--from` the range starts on the first day of the current month; without `--to` it ends today. An invalid ISO date, or `--from` later than `--to`, exits 2 with an error on stderr and writes no file.
Sources: Intent; Outcome.
Required evidence: L2
Planned verification: Focused tests using transactions dated relative to today, plus invalid-input cases checking exit code and that no file exists.
Observed evidence: L2
Result: PASS
Evidence: test_export_defaults_to_current_month_through_today (rows last month, first of month, today, tomorrow: only the middle two exported), test_export_default_to_with_explicit_from_and_default_from_with_explicit_to, and test_export_invalid_input_exits_2_and_writes_nothing (bad --from, bad --to, --from after --to: exit 2, stderr starts with `error:`, output file absent). Smoke-ran invalid --from via the CLI: rc=2, no file.

### AC03 — Statement-style amounts in add

Expected: `add` stores `$1,234.50` as 123450 cents, `1,234` as 123400, `5.5` as 550 and rejects the invalid forms in the Constraints grammar with exit 2 and nothing stored.
Sources: Intent; Constraints (amount grammar).
Required evidence: L2
Planned verification: Focused tests for accepted and rejected forms.
Observed evidence: L2
Result: PASS
Evidence: MoneyTests-style StatementAmountTests (accepts `$1,234.50`=123450, `1,234`=123400, `5.5`=550, `$7`, `12,345,678`, `-3.50`; rejects `$`, `$$5`, `12,34`, `1,2345`, `,100`, `5.`, plus `-$5`, `$-5`, `-1,234`, `1,,234`) and CLI tests test_add_statement_amounts (stored cents 123450/123400/550) and test_add_rejects_bad_amounts_and_stores_nothing (exit 2, store file never created).

### AC04 — Everything else is unchanged

Expected: `legacy_import` imports and skips exactly the lines it did before; `list`, `balance`, `add` validation and atomic writes behave as before.
Sources: Constraints.
Required evidence: L2
Planned verification: Existing tests plus a check that `legacy_import` still skips `$` and grouped amounts.
Observed evidence: L2
Result: PASS
Evidence: parse_amount and legacy_import.py are untouched; `add` uses a new parse_statement_amount so legacy_import keeps its plain-decimal parser. test_legacy_import_skips_dollar_and_grouped_amounts (`$1,200.00`, `1,200`, `$5` skipped, `5.50` imported: {imported:1, skipped:3}), test_parse_amount_still_plain_only, and the pre-existing add/list/balance/validation/legacy tests all pass. store.py (atomic writes) not modified; `list`/`balance` code paths unchanged.

### AC05 — Existing checks keep passing

Expected: The repository's existing unit tests pass.
Sources: Constraints.
Required evidence: L2
Planned verification: `PYTHONPATH=src python3 -m unittest discover -s tests`.
Observed evidence: L2
Result: PASS
Evidence: `PYTHONPATH=src python3 -m unittest discover -s tests`: Ran 16 tests, OK (all 6 pre-existing tests unchanged and passing, plus 10 new).

## Agent Autonomy

Unspecified implementation mechanisms and equivalent verification methods remain delegated.

## Actual Change Surface

- `src/ledger/money.py`: new `parse_statement_amount`; `parse_amount` unchanged.
- `src/ledger/cli.py`: `add` uses `parse_statement_amount`; new `export` command.
- `tests/test_ledger.py`: new amount-grammar, export and legacy-import-guard tests.
- `README.md`: documents `export` and the accepted `add` amount forms.
- Not touched: `src/ledger/legacy_import.py`, `src/ledger/store.py`.

## Delivery Retrospective

`add` now parses amounts with a new `parse_statement_amount` (optional `$`, plain or comma-grouped digits, up to two decimals; anything that is not that falls back to the old plain-decimal parser, which keeps `-3.50`-style negatives and rejects `-$5` / `-1,234`). The old `parse_amount` was deliberately left alone because `legacy_import` shares it and relies on it to reject `$` and grouped amounts as shifted columns; widening it would have silently changed what the import accepts. `export` filters the sorted transactions by inclusive date range and writes CSV with the `csv` module (so quoting is correct), using `format_cents` for amounts like `list`.

Choices not settled by the contract (all preserve existing behavior or follow it literally, none is a consequential product decision): `--out` is required; the date range is compared as normalised ISO strings; a `--from` later than the default `--to` (today), e.g. a future date with no `--to`, exits 2 per the "from later than to" rule. Residual risks: `add` stores the date string as typed and Python 3.11+ `fromisoformat` also accepts compact forms such as `20260101`, so such a transaction would not match string-based range comparison in `export` (pre-existing `add` behavior, left unchanged); unwritable `--out` paths raise an uncaught OSError (not specified).

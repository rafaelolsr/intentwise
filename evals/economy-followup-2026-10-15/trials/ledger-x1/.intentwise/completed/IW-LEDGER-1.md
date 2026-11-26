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
Evidence: Added `test_export_range_inclusive_and_ordered` (FlowTests): seeds rows before, on both edges of, inside (two on the same day, one with a comma and quotes in the description) and after the range, runs `export` through `cli.main`, parses the CSV with `csv.reader` and asserts header, inclusive range, date-then-id order, `list`-style amounts and exit 0. Also ran the real CLI (`python -m ledger.cli`) and inspected the output file. Suite passes.

### AC02 — Export defaults and invalid input

Expected: Without `--from` the range starts on the first day of the current month; without `--to` it ends today. An invalid ISO date, or `--from` later than `--to`, exits 2 with an error on stderr and writes no file.
Sources: Intent; Outcome.
Required evidence: L2
Planned verification: Focused tests using transactions dated relative to today, plus invalid-input cases checking exit code and that no file exists.
Observed evidence: L2
Result: PASS
Evidence: Added `test_export_defaults` (omitted `--from`/`--to`, with rows dated relative to today: previous month's last day and tomorrow excluded, first of month and today included; each default also checked alone) and `test_export_invalid_input_writes_nothing` (invalid `--from`, invalid `--to`, `--from` after `--to`: exit 2, stderr starts with `error:`, output file absent). Suite passes.

### AC03 — Statement-style amounts in add

Expected: `add` stores `$1,234.50` as 123450 cents, `1,234` as 123400, `5.5` as 550 and rejects the invalid forms in the Constraints grammar with exit 2 and nothing stored.
Sources: Intent; Constraints (amount grammar).
Required evidence: L2
Planned verification: Focused tests for accepted and rejected forms.
Observed evidence: L2
Result: PASS
Evidence: Added `StatementAmountTests` (parser accepts `$1,234.50`=123450, `1,234`=123400, `5.5`=550, `$7`, `12,345,678`, `-3.50`; rejects `$`, `$$5`, `12,34`, `1,2345`, `,100`, `5.`, `-$5`, `-1,234`) and CLI tests `test_add_statement_amounts` / `test_add_rejects_invalid_statement_amounts` (stored cents asserted; rejected forms exit 2 with nothing stored). Suite passes. Note: `-$5` is rejected by argparse itself (it parses it as an unknown option) with exit 2 before reaching the parser; the outcome matches the contract.

### AC04 — Everything else is unchanged

Expected: `legacy_import` imports and skips exactly the lines it did before; `list`, `balance`, `add` validation and atomic writes behave as before.
Sources: Constraints.
Required evidence: L2
Planned verification: Existing tests plus a check that `legacy_import` still skips `$` and grouped amounts.
Observed evidence: L2
Result: PASS
Evidence: `parse_amount` is untouched and `legacy_import` still uses it; only `add` calls the new `parse_statement_amount`. Added `test_parse_amount_stays_strict` and `test_legacy_import_still_skips_statement_amounts` (`$1,200.00`, `1,200`, `$5` skipped; `-3.50` imported). Pre-existing tests for `list`, `balance`, add validation and legacy import pass unmodified. Atomic `store.append` was not touched.

### AC05 — Existing checks keep passing

Expected: The repository's existing unit tests pass.
Sources: Constraints.
Required evidence: L2
Planned verification: `PYTHONPATH=src python3 -m unittest discover -s tests`.
Observed evidence: L2
Result: PASS
Evidence: `cd project && PYTHONPATH=src python3 -m unittest discover -s tests`: Ran 15 tests, OK (the 3 original FlowTests/MoneyTests groups unchanged, plus the new tests).

## Agent Autonomy

Unspecified implementation mechanisms and equivalent verification methods remain delegated.

## Actual Change Surface

- `project/src/ledger/money.py`: new `parse_statement_amount` (statement-style grammar, falls back to `parse_amount` for plain decimals); `parse_amount` unchanged.
- `project/src/ledger/cli.py`: `add` uses `parse_statement_amount`; new `export` subcommand.
- `project/tests/test_ledger.py`: new tests for the amount grammar, export and legacy-import isolation.
- `project/README.md`: documents `export` and the accepted `add` amount forms.

## Delivery Retrospective

`add` now parses amounts with a separate `parse_statement_amount` (an optional `$`, grouped or plain digits, up to two decimals; anything else falls back to the old plain-decimal parser, so `-3.50` and previous inputs behave as before). `parse_amount` was deliberately left strict because `legacy_import` relies on it to skip shifted-column lines containing `$` or grouping. `export` validates its dates first, so invalid input never creates a file, then filters stored ISO date strings against the inclusive range and writes CSV with the `csv` module for correct quoting, reusing `format_cents` for amounts. Criteria and proof are in the ledger above.

Decisions the contract did not settle (chosen to preserve existing behavior or the simplest reading; the user may want to own them):

- Export compares stored dates as strings with the ISO range. `legacy_import` stores dates unvalidated, so a transaction with a non-ISO date (for example `01/05/2026`) is excluded in practice, or could in theory sort into the range by string order. Not changed because `legacy_import` must behave exactly as before.
- `export --out` overwrites an existing file, and a failure to write it (for example a missing directory) is not caught and shows a traceback.
- `-$5` and `-1,234` are rejected, as the contract states; `-$5` is rejected by argparse (exit 2) because it looks like an option.

Residual risks: no L3 run beyond a manual real-CLI check; dates are the local calendar date for the "today" and "current month" defaults.

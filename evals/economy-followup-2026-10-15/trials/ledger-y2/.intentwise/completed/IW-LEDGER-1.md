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
Evidence: Added `export` subcommand. `ExportTests.test_range_inclusive_ordered_and_quoted` seeds rows before, on both edges of, and after the range (plus two same-day rows inserted out of order and a description with a comma and quotes) and asserts the parsed CSV: header, inclusive range, date-then-id order, `list`-style amounts, correct quoting; exit code 0. Also ran the real CLI once and inspected the file (`2026-03-01,"a, ""b""",1234.50`).

### AC02 — Export defaults and invalid input

Expected: Without `--from` the range starts on the first day of the current month; without `--to` it ends today. An invalid ISO date, or `--from` later than `--to`, exits 2 with an error on stderr and writes no file.
Sources: Intent; Outcome.
Required evidence: L2
Planned verification: Focused tests using transactions dated relative to today, plus invalid-input cases checking exit code and that no file exists.
Observed evidence: L2
Result: PASS
Evidence: `test_defaults_current_month_to_today` seeds a previous-month row, first-of-month, today and a future row and asserts only the last two are exported with no flags. `test_invalid_input_exits_2_and_writes_nothing` covers invalid `--from`, invalid `--to` and `--from` later than `--to`: exit 2, stderr starts with `error:`, no output file. Real CLI run with `--from x` gave rc=2 and no file.

### AC03 — Statement-style amounts in add

Expected: `add` stores `$1,234.50` as 123450 cents, `1,234` as 123400, `5.5` as 550 and rejects the invalid forms in the Constraints grammar with exit 2 and nothing stored.
Sources: Intent; Constraints (amount grammar).
Required evidence: L2
Planned verification: Focused tests for accepted and rejected forms.
Observed evidence: L2
Result: PASS
Evidence: `StatementAmountTests` and `test_add_statement_amounts` assert `$1,234.50` -> 123450, `1,234` -> 123400, `5.5` -> 550, and also `$7`, `12,345,678`, `-3.50`; `test_add_rejects_bad_statement_amounts` asserts `$`, `$$5`, `12,34`, `1,2345`, `,100`, `5.` exit 2 with nothing stored. Also rejected at parser level: `-$5`, `-1,234`.

### AC04 — Everything else is unchanged

Expected: `legacy_import` imports and skips exactly the lines it did before; `list`, `balance`, `add` validation and atomic writes behave as before.
Sources: Constraints.
Required evidence: L2
Planned verification: Existing tests plus a check that `legacy_import` still skips `$` and grouped amounts.
Observed evidence: L2
Result: PASS
Evidence: Statement parsing lives in a new `parse_statement_amount` used only by `add`; `parse_amount` is unchanged, so `legacy_import` is untouched. `test_legacy_import_still_skips_statement_amounts` asserts `$1,200.00`, `1,200`, `$5` are skipped and `5.5` imported; `test_plain_parser_still_strict` asserts `parse_amount` still rejects them. Pre-existing list/balance/add-validation/legacy tests pass unmodified. Atomic `store.append` was not touched.

### AC05 — Existing checks keep passing

Expected: The repository's existing unit tests pass.
Sources: Constraints.
Required evidence: L2
Planned verification: `PYTHONPATH=src python3 -m unittest discover -s tests`.
Observed evidence: L2
Result: PASS
Evidence: `cd project && PYTHONPATH=src python3 -m unittest discover -s tests` -> Ran 15 tests, OK (the 5 pre-existing tests unmodified plus 10 new).

## Agent Autonomy

Unspecified implementation mechanisms and equivalent verification methods remain delegated.

## Actual Change Surface

- `src/ledger/money.py`: new `parse_statement_amount`; `parse_amount` unchanged.
- `src/ledger/cli.py`: `add` uses `parse_statement_amount`; new `export` subcommand.
- `tests/test_ledger.py`: statement-amount, `add`, `legacy_import` regression and export tests.
- `README.md`: documents `export` and the accepted `add` amount forms.
- `src/ledger/legacy_import.py`, `src/ledger/store.py`: not modified.

## Delivery Retrospective

### What changed

`ledger export` writes a date-range CSV and `ledger add` accepts `$` and thousands grouping.

### How it works

`parse_amount` is shared with `legacy_import`, which relies on it rejecting `$` and grouped amounts as shifted columns, so widening it would have changed the import (a protected constraint). A separate `parse_statement_amount` handles the new grammar for `add` only: negatives go straight to the plain parser, other inputs must match the grouped grammar, then `$` and commas are stripped and the plain parser computes cents. `export` validates dates before opening the output file, so errors leave no file, then writes rows via the `csv` module.

### Trade-offs

The contract left these unspecified; I chose the behavior closest to existing conventions and did not need user input. `export` overwrites an existing `--out` file and prints nothing on success; `--out` is required (argparse exits 2 if missing). Date filtering compares ISO strings, so transactions with non-ISO dates (possible via `legacy_import`, which does not validate dates) are filtered lexically rather than rejected.

### Residual risks

Existing non-ISO dates imported by `legacy_import` may be included or excluded unexpectedly by `export`. The tests that depend on today's date are computed relative to today but would be flaky only across a midnight boundary.

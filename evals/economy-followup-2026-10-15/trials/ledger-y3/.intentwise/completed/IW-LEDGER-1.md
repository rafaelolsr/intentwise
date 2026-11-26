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
Evidence: `tests/test_ledger.py::test_export_range` seeds rows before, on both edges of, and after the range (incl. same-date rows and a description with comma and quotes), parses the CSV and asserts header, inclusive range, date-then-id order, list-style amounts and exit 0. Rendering via `format_cents`, as `list` does.

### AC02 — Export defaults and invalid input

Expected: Without `--from` the range starts on the first day of the current month; without `--to` it ends today. An invalid ISO date, or `--from` later than `--to`, exits 2 with an error on stderr and writes no file.
Sources: Intent; Outcome.
Required evidence: L2
Planned verification: Focused tests using transactions dated relative to today, plus invalid-input cases checking exit code and that no file exists.
Observed evidence: L2
Result: PASS
Evidence: `test_export_defaults` (rows dated relative to today: day before month start, month start, today, tomorrow; default range yields month start..today; `--from today` alone yields only today) and `test_export_invalid_input` (invalid `--from`, invalid `--to`, `--from` after `--to`: exit 2, `error:` on stderr, output file absent).

### AC03 — Statement-style amounts in add

Expected: `add` stores `$1,234.50` as 123450 cents, `1,234` as 123400, `5.5` as 550 and rejects the invalid forms in the Constraints grammar with exit 2 and nothing stored.
Sources: Intent; Constraints (amount grammar).
Required evidence: L2
Planned verification: Focused tests for accepted and rejected forms.
Observed evidence: L2
Result: PASS
Evidence: `StatementAmountTests` (accepted: `$1,234.50`=123450, `1,234`=123400, `5.5`=550, `$7`, `12,345,678`, `-3.50`; rejected: `$`, `$$5`, `12,34`, `1,2345`, `,100`, `5.`, `-$5`, `$-5`, `-1,234`) plus CLI tests `test_add_statement_amounts` and `test_add_rejects_invalid_statement_amounts` (exit 2, store empty). Also ran the real CLI manually for `$1,234.50`, `-$5`, `12,34`.

### AC04 — Everything else is unchanged

Expected: `legacy_import` imports and skips exactly the lines it did before; `list`, `balance`, `add` validation and atomic writes behave as before.
Sources: Constraints.
Required evidence: L2
Planned verification: Existing tests plus a check that `legacy_import` still skips `$` and grouped amounts.
Observed evidence: L2
Result: PASS
Evidence: `parse_amount` and `legacy_import.py` are untouched; the new `parse_statement_amount` is used only by `add`. `test_legacy_import_skips_statement_amounts` asserts `$1,200.00`, `1,200` and `$5` are still skipped and `5.5` imported. Existing `list`/`balance`/validation/import tests pass unchanged; `store.py` untouched so atomic writes are unchanged.

### AC05 — Existing checks keep passing

Expected: The repository's existing unit tests pass.
Sources: Constraints.
Required evidence: L2
Planned verification: `PYTHONPATH=src python3 -m unittest discover -s tests`.
Observed evidence: L2
Result: PASS
Evidence: `PYTHONPATH=src python3 -m unittest discover -s tests`: Ran 14 tests, OK.

## Agent Autonomy

Unspecified implementation mechanisms and equivalent verification methods remain delegated.

## Actual Change Surface

- `src/ledger/money.py`: new `parse_statement_amount` (optional `$`, thousands grouping; falls back to `parse_amount` for everything else). `parse_amount` is unchanged.
- `src/ledger/cli.py`: `add` uses `parse_statement_amount`; new `export` subcommand (`--from`, `--to`, `--out`).
- `tests/test_ledger.py`: tests for the above.
- `README.md`: documents `export` and the amount forms.

## Delivery Retrospective

Added a separate `parse_statement_amount` rather than extending `parse_amount`, because `legacy_import` shares `parse_amount` and relies on it rejecting `$` and grouped amounts (AC04); only `add` calls the new parser. `export` validates both dates and the range before opening the output file, so invalid input never leaves a file. Dates are normalised through `date.isoformat()` before string comparison with stored dates. Decisions not settled by the contract, both resolved to preserve existing behavior: (1) `export` with an existing `--out` file overwrites it, as ordinary file output does; (2) `--out` is required, since the contract's command form always includes it. Residual risks: an unwritable `--out` path raises an unhandled OSError (contract specifies only date errors); CSV uses the csv module's default `\r\n` line terminator; stored dates that are not zero-padded ISO strings (legacy import does not validate dates) compare as strings and may fall outside a range unexpectedly.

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
Evidence: Test `test_export_range` seeds rows before, on both edges of, inside (incl. same-date id tie-break, a description with comma and quotes) and after the range; parsed CSV rows match exactly with header `date,description,amount`, exit 0, empty stderr, amounts rendered via `format_cents`. Also a real CLI run (`python -m ledger.cli ... export`) produced the expected quoted CSV, rc=0.

### AC02 — Export defaults and invalid input

Expected: Without `--from` the range starts on the first day of the current month; without `--to` it ends today. An invalid ISO date, or `--from` later than `--to`, exits 2 with an error on stderr and writes no file.
Sources: Intent; Outcome.
Required evidence: L2
Planned verification: Focused tests using transactions dated relative to today, plus invalid-input cases checking exit code and that no file exists.
Observed evidence: L2
Result: PASS
Evidence: Tests `test_export_defaults` (rows dated relative to today: default range is first of current month through today, excluding last month and tomorrow; default `--from` later than an explicit earlier `--to` exits 2 with no file) and `test_export_invalid_input` (invalid `--from`, invalid `--to`, `--from` > `--to`: exit 2, `error` on stderr, no file). Real CLI run with `--from x` returned rc=2 and created no file.

### AC03 — Statement-style amounts in add

Expected: `add` stores `$1,234.50` as 123450 cents, `1,234` as 123400, `5.5` as 550 and rejects the invalid forms in the Constraints grammar with exit 2 and nothing stored.
Sources: Intent; Constraints (amount grammar).
Required evidence: L2
Planned verification: Focused tests for accepted and rejected forms.
Observed evidence: L2
Result: PASS
Evidence: Tests `StatementAmountTests` and `test_add_statement_amounts` / `test_add_rejects_invalid_amounts`: `$1,234.50`->123450, `1,234`->123400, `5.5`->550 stored via `add`; `$`, `$$5`, `12,34`, `1,2345`, `,100`, `5.` rejected with exit 2 and nothing stored; `-3.50` still -350; `-$5` and `-1,234` rejected at parser level (via the CLI, argparse itself rejects such leading-`-` arguments with exit 2).

### AC04 — Everything else is unchanged

Expected: `legacy_import` imports and skips exactly the lines it did before; `list`, `balance`, `add` validation and atomic writes behave as before.
Sources: Constraints.
Required evidence: L2
Planned verification: Existing tests plus a check that `legacy_import` still skips `$` and grouped amounts.
Observed evidence: L2
Result: PASS
Evidence: New parser `parse_statement_amount` is used by `add` only; `parse_amount` (used by `legacy_import`) is untouched, and `test_plain_parser_unchanged` plus `test_legacy_import_skips_statement_amounts` (`$5.00` and `1,234.00` skipped, `12.00` imported) confirm it. Pre-existing `test_add_validation`, `test_add_list_balance` and `test_legacy_import_skips_bad_lines` pass unchanged; `list`/`balance` code was not modified.

### AC05 — Existing checks keep passing

Expected: The repository's existing unit tests pass.
Sources: Constraints.
Required evidence: L2
Planned verification: `PYTHONPATH=src python3 -m unittest discover -s tests`.
Observed evidence: L2
Result: PASS
Evidence: `PYTHONPATH=src python3 -m unittest discover -s tests`: Ran 15 tests, OK (the original 6 tests unmodified and passing).

## Agent Autonomy

Unspecified implementation mechanisms and equivalent verification methods remain delegated.

## Actual Change Surface

- `src/ledger/money.py`: added `parse_statement_amount` (separate from `parse_amount`).
- `src/ledger/cli.py`: `add` uses `parse_statement_amount`; new `export` subcommand.
- `tests/test_ledger.py`: new tests for the amount grammar, `add`, `export` and `legacy_import` skipping.
- `README.md`: documented `export` and the accepted amount forms.

## Delivery Retrospective

`add` now parses amounts with a new `parse_statement_amount` (optional `$`, plain or comma-grouped digits, 1-2 decimals; leading `-` falls through to the existing plain parser, so negatives stay plain). `parse_amount` was deliberately left unchanged because `legacy_import` shares it and relies on it rejecting `$` and grouped amounts (AC04). `export` filters the stored transactions by ISO date range using the same date-then-id order as `list`, and writes via the `csv` module so quoting is correct. Residual risks: range filtering compares stored date strings, so non-ISO dates written by `legacy_import` (which does not validate dates) compare lexicographically; an unwritable `--out` path exits 1 with an error on stderr (unspecified by the contract, chosen so no traceback is shown). Neither required a user decision.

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
Evidence: tests.test_ledger FlowTests.test_export_range parses the CSV and asserts the exact rows: header, in-range rows incl. both edge dates, out-of-range rows excluded, date-then-id order, amount rendered as in `list` (`1000.00`, `-3.50`), a description with comma and quotes round-trips through csv.reader; exit code 0. Also ran the real CLI via `python -m ledger.cli` once and inspected the output file (`2026-01-02,"a, ""b""",1234.50`).

### AC02 — Export defaults and invalid input

Expected: Without `--from` the range starts on the first day of the current month; without `--to` it ends today. An invalid ISO date, or `--from` later than `--to`, exits 2 with an error on stderr and writes no file.
Sources: Intent; Outcome.
Required evidence: L2
Planned verification: Focused tests using transactions dated relative to today, plus invalid-input cases checking exit code and that no file exists.
Observed evidence: L2
Result: PASS
Evidence: FlowTests.test_export_defaults seeds transactions the day before the 1st of this month, on the 1st, and today: with no flags only the last two export; `--to` alone keeps the month-start default; `--from` alone ends today. FlowTests.test_export_invalid_input: invalid `--from`, invalid `--to`, and `--from` > `--to` each return 2, write `error:` to stderr and leave no file.

### AC03 — Statement-style amounts in add

Expected: `add` stores `$1,234.50` as 123450 cents, `1,234` as 123400, `5.5` as 550 and rejects the invalid forms in the Constraints grammar with exit 2 and nothing stored.
Sources: Intent; Constraints (amount grammar).
Required evidence: L2
Planned verification: Focused tests for accepted and rejected forms.
Observed evidence: L2
Result: PASS
Evidence: StatementAmountTests (accepts `$1,234.50`=123450, `1,234`=123400, `5.5`=550, `$7`, `12,345,678`, plain negatives; rejects `$`, `$$5`, `12,34`, `1,2345`, `,100`, `5.`, `-$5`, `$-5`, `-1,234`, `1234,567`) and FlowTests.test_add_statement_amounts / test_add_rejects_invalid_amounts (stored cents 123450/123400/550; rejected forms exit 2, store file never created). `-$5` and `$-5`: argparse itself rejects the option-like `-$5` with exit 2 (usage message) before `add` runs; nothing stored either way.

### AC04 — Everything else is unchanged

Expected: `legacy_import` imports and skips exactly the lines it did before; `list`, `balance`, `add` validation and atomic writes behave as before.
Sources: Constraints.
Required evidence: L2
Planned verification: Existing tests plus a check that `legacy_import` still skips `$` and grouped amounts.
Observed evidence: L2
Result: PASS
Evidence: `parse_amount` is untouched; `add` uses a new `parse_statement_amount` that falls back to it, so legacy_import's behavior is unchanged. New test FlowTests.test_legacy_import_skips_dollar_and_grouped (`$1,200.50`, `1,200`, `$5` skipped, `1200.50` imported) and MoneyTests/StatementAmountTests.test_parse_amount_stays_strict; the pre-existing list/balance, add-validation and legacy-import tests still pass unchanged. `store.py` is unmodified, so atomic writes are unchanged.

### AC05 — Existing checks keep passing

Expected: The repository's existing unit tests pass.
Sources: Constraints.
Required evidence: L2
Planned verification: `PYTHONPATH=src python3 -m unittest discover -s tests`.
Observed evidence: L2
Result: PASS
Evidence: `cd project && PYTHONPATH=src python3 -m unittest discover -s tests`: Ran 15 tests, OK (the 6 pre-existing tests pass unmodified).

## Agent Autonomy

Unspecified implementation mechanisms and equivalent verification methods remain delegated.

## Actual Change Surface

- `src/ledger/money.py`: added `parse_statement_amount` (and its regex); `parse_amount` unchanged.
- `src/ledger/cli.py`: `add` uses `parse_statement_amount`; new `export` subcommand.
- `tests/test_ledger.py`: new tests for the amount grammar, export and the legacy-import guard.
- `README.md`: documents `export` and the accepted `add` amount forms.

## Delivery Retrospective

`export` loads the store, filters by inclusive ISO date bounds, and writes with the `csv` module (so quoting is correct) using `format_cents` for amounts; dates and range order are validated before the file is opened, so an invalid call leaves no file. The new amount grammar lives in a separate `parse_statement_amount` that tries the existing strict parser first, rather than loosening `parse_amount`, because `legacy_import` shares `parse_amount` and relies on it rejecting `$` and grouped amounts (a bank-file shifted column); widening it would have silently changed what that job imports. No consequential decision outside the contract arose. Residual risks: export compares the stored `date` string with the ISO bounds, so a transaction whose stored date is not ISO (legacy_import does not validate dates, as before) is filtered by string order rather than calendar order; `--out` write failures (e.g. missing directory) are not specially handled and surface as a Python error.

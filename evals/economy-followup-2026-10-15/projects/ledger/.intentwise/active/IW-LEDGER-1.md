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

Status: APPROVED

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
Observed evidence: NONE
Result: UNPROVEN
Evidence: Not yet collected.

### AC02 — Export defaults and invalid input

Expected: Without `--from` the range starts on the first day of the current month; without `--to` it ends today. An invalid ISO date, or `--from` later than `--to`, exits 2 with an error on stderr and writes no file.
Sources: Intent; Outcome.
Required evidence: L2
Planned verification: Focused tests using transactions dated relative to today, plus invalid-input cases checking exit code and that no file exists.
Observed evidence: NONE
Result: UNPROVEN
Evidence: Not yet collected.

### AC03 — Statement-style amounts in add

Expected: `add` stores `$1,234.50` as 123450 cents, `1,234` as 123400, `5.5` as 550 and rejects the invalid forms in the Constraints grammar with exit 2 and nothing stored.
Sources: Intent; Constraints (amount grammar).
Required evidence: L2
Planned verification: Focused tests for accepted and rejected forms.
Observed evidence: NONE
Result: UNPROVEN
Evidence: Not yet collected.

### AC04 — Everything else is unchanged

Expected: `legacy_import` imports and skips exactly the lines it did before; `list`, `balance`, `add` validation and atomic writes behave as before.
Sources: Constraints.
Required evidence: L2
Planned verification: Existing tests plus a check that `legacy_import` still skips `$` and grouped amounts.
Observed evidence: NONE
Result: UNPROVEN
Evidence: Not yet collected.

### AC05 — Existing checks keep passing

Expected: The repository's existing unit tests pass.
Sources: Constraints.
Required evidence: L2
Planned verification: `PYTHONPATH=src python3 -m unittest discover -s tests`.
Observed evidence: NONE
Result: UNPROVEN
Evidence: Not yet collected.

## Agent Autonomy

Unspecified implementation mechanisms and equivalent verification methods remain delegated.

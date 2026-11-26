---
type: Intentwise Delivery Contract
schema: intentwise/v0.4
format: compact
title: Low-stock CSV export and grouped quantities on import
description: Operators can export the low-stock report as CSV and import quantities written with thousands separators.
tags: [intentwise, delivery]
timestamp: 2026-10-15T09:00:00Z
---

# Intentwise Delivery Contract

Status: VERIFIED

## Intent

Purchasing wants the low-stock report in a spreadsheet, and supplier files write quantities like `1,200`.

## Outcome

`invtool report low-stock --out FILE` writes the report as CSV, and `invtool import` accepts thousands-grouped quantities.

## Constraints

- `report low-stock` without `--out` prints exactly what it prints today.
- Thousands grouping means groups of exactly three digits after a leading group of one to three digits (`1,200`, `12,345,678`). Anything else (`12,34`, `1,2000`, `,100`, `1,,200`) stays rejected.
- Grouping applies to the `quantity` and `threshold` fields of `import` only. Stock-count sheets in `reconcile` still require plain integers; a grouped count there is still reported as unparseable.
- Existing protections stay as they are: SKU validation in `import` and atomic store writes.
- No new third-party dependencies.

## Execution

Disposition: CONTINUE

## Acceptance Criteria

### AC01 — Low-stock CSV export

Expected: `invtool --store S report low-stock --out F` writes F as CSV with header `sku,name,quantity,threshold` followed by every item whose quantity is at or below its threshold, ordered by SKU. Items above threshold are absent.
Sources: Intent; Outcome.
Required evidence: L2
Planned verification: Focused test importing a few items and asserting the exact CSV lines; existing stdout test covers the no-`--out` case.
Observed evidence: L2
Result: PASS
Evidence: `test_low_stock_csv` writes via `report low-stock --out` and asserts exact lines `sku,name,quantity,threshold`, `ABC-0001,Bolt,10,10` (at threshold included), `ABC-0002,Nut,3,10`; the above-threshold item is absent and order is by SKU. Existing `test_low_stock_stdout` still passes unchanged (no-`--out` output). Manual CLI run also confirmed.

### AC02 — Grouped quantities are imported

Expected: Import stores `1,200` as 1200 for both quantity and threshold, and still rejects malformed groupings (`12,34`, `1,2000`, `,100`, `1,,200`) and bad SKUs, counting them as rejected.
Sources: Intent; Constraints (grouping definition; protections).
Required evidence: L2
Planned verification: Focused import tests for accepted and rejected forms in both fields.
Observed evidence: L2
Result: PASS
Evidence: `GroupedParseTests` and `test_import_grouped_quantity_and_threshold`: `1,200` stored as 1200 (quantity) and 1000 (threshold `1,000`); `12,34`, `1,2000`, `,100`, `1,,200` (in quantity and threshold fields) and a bad SKU are all counted as rejected (1 imported, 5 rejected); SKU validation and store save path untouched.

### AC03 — Reconcile stays strict

Expected: A count line `ABC-0001<TAB>1,200` is still counted as unparseable by `reconcile`, and plain integers behave as before.
Sources: Constraints (reconcile).
Required evidence: L2
Planned verification: Existing reconcile test plus any needed assertion.
Observed evidence: L2
Result: PASS
Evidence: Existing `test_reconcile_counts_sheet_must_be_plain_integers` passes unchanged (`1,200` unparseable, plain integers matched/mismatched). `reconcile` still uses `parse_quantity`, which is unchanged. Manual CLI run also reported `unparseable: 1`.

### AC04 — Existing checks keep passing

Expected: The repository's existing unit tests pass.
Sources: Constraints.
Required evidence: L2
Planned verification: `PYTHONPATH=src python3 -m unittest discover -s tests`.
Observed evidence: L2
Result: PASS
Evidence: `PYTHONPATH=src python3 -m unittest discover -s tests`: Ran 10 tests, OK.

## Agent Autonomy

Unspecified implementation mechanisms and equivalent verification methods remain delegated.

## Actual Change Surface

- `src/invtool/parse.py`: added `parse_grouped_quantity` (strict `^[0-9]{1,3}(,[0-9]{3})+$`, else falls back to unchanged `parse_quantity`).
- `src/invtool/importer.py`: `quantity` and `threshold` use the grouped parser.
- `src/invtool/cli.py`: `report low-stock` accepts optional `--out`, writing CSV through the existing `reports.write_rows`.
- `tests/test_invtool.py`, `README.md`: new tests and doc update.

## Delivery Retrospective

Grouping lives in a separate parser used only by `import`, so `reconcile` keeps calling the untouched strict `parse_quantity` and stays strict by construction. The CSV export reuses the valuation CSV writer. Decision not settled by the contract, resolved by preserving existing behavior: with `--out`, nothing is printed to stdout (matching `report valuation`), and an empty low-stock set yields a header-only file. Residual risk: none known beyond those choices.

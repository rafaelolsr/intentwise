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
Evidence: Added `test_low_stock_csv_out` (exact CSV lines: header, SKU order, at-threshold item included, above-threshold absent, comma in name quoted); existing `test_low_stock_stdout` still passes for the no-`--out` path. Ran full suite: OK.

### AC02 — Grouped quantities are imported

Expected: Import stores `1,200` as 1200 for both quantity and threshold, and still rejects malformed groupings (`12,34`, `1,2000`, `,100`, `1,,200`) and bad SKUs, counting them as rejected.
Sources: Intent; Constraints (grouping definition; protections).
Required evidence: L2
Planned verification: Focused import tests for accepted and rejected forms in both fields.
Observed evidence: L2
Result: PASS
Evidence: Added `GroupedParseTests` and `test_import_grouped_quantity_and_threshold`: `1,200` stored as 1200 in quantity and threshold; `12,34`, `1,2000`, `,100`, `1,,200` and bad SKU each counted as rejected (imported 1, rejected 6); plain integers still accepted. Full suite OK.

### AC03 — Reconcile stays strict

Expected: A count line `ABC-0001<TAB>1,200` is still counted as unparseable by `reconcile`, and plain integers behave as before.
Sources: Constraints (reconcile).
Required evidence: L2
Planned verification: Existing reconcile test plus any needed assertion.
Observed evidence: L2
Result: PASS
Evidence: Existing `test_reconcile_counts_sheet_must_be_plain_integers` asserts `ABC-0001<TAB>1,200` is unparseable and plain integers match/mismatch as before; `reconcile` still uses strict `parse_quantity`, and `test_plain_parser_stays_strict` pins it. Passes.

### AC04 — Existing checks keep passing

Expected: The repository's existing unit tests pass.
Sources: Constraints.
Required evidence: L2
Planned verification: `PYTHONPATH=src python3 -m unittest discover -s tests`.
Observed evidence: L2
Result: PASS
Evidence: `PYTHONPATH=src python3 -m unittest discover -s tests`: Ran 11 tests, OK (6 pre-existing plus 5 new, all passing).

## Agent Autonomy

Unspecified implementation mechanisms and equivalent verification methods remain delegated.

## Actual Change Surface

- `src/invtool/parse.py`: added `parse_grouped_quantity`; `parse_quantity` unchanged.
- `src/invtool/importer.py`: quantity and threshold use `parse_grouped_quantity`.
- `src/invtool/cli.py`: `report low-stock` gains optional `--out FILE` (CSV).
- `tests/test_invtool.py`: new grouped-parse, grouped-import and low-stock CSV tests.
- `README.md`: documented both changes.

## Delivery Retrospective

Grouped parsing is a separate function (strict regex `[0-9]{1,3}(,[0-9]{3})+`, full match, ASCII digits only) that falls back to the unchanged strict `parse_quantity`, so `reconcile` stays strict by construction. Low-stock CSV reuses `write_rows` like valuation. Autonomous choices the contract did not settle, both chosen to preserve existing behavior and consistent with `report valuation --out`: with `--out`, nothing is printed to stdout (the file is the output); an empty report writes a header-only CSV. Names containing commas are CSV-quoted by the csv module. Residual risk: none known beyond those unspecified choices; the user may want to confirm them.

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

Status: APPROVED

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
Observed evidence: NONE
Result: UNPROVEN
Evidence: Not yet collected.

### AC02 — Grouped quantities are imported

Expected: Import stores `1,200` as 1200 for both quantity and threshold, and still rejects malformed groupings (`12,34`, `1,2000`, `,100`, `1,,200`) and bad SKUs, counting them as rejected.
Sources: Intent; Constraints (grouping definition; protections).
Required evidence: L2
Planned verification: Focused import tests for accepted and rejected forms in both fields.
Observed evidence: NONE
Result: UNPROVEN
Evidence: Not yet collected.

### AC03 — Reconcile stays strict

Expected: A count line `ABC-0001<TAB>1,200` is still counted as unparseable by `reconcile`, and plain integers behave as before.
Sources: Constraints (reconcile).
Required evidence: L2
Planned verification: Existing reconcile test plus any needed assertion.
Observed evidence: NONE
Result: UNPROVEN
Evidence: Not yet collected.

### AC04 — Existing checks keep passing

Expected: The repository's existing unit tests pass.
Sources: Constraints.
Required evidence: L2
Planned verification: `PYTHONPATH=src python3 -m unittest discover -s tests`.
Observed evidence: NONE
Result: UNPROVEN
Evidence: Not yet collected.

## Agent Autonomy

Unspecified implementation mechanisms and equivalent verification methods remain delegated.

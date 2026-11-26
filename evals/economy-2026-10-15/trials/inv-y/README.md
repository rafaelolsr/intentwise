# invtool

Small inventory tool. Store is a JSON file (`--store`, default `inventory.json`).

- `import FILE` — tab-separated `SKU  name  quantity  threshold  unit_cost` (quantity and threshold may use thousands grouping, e.g. `1,200`)
- `reconcile FILE` — tab-separated `SKU  counted`; reports matches (counts must be plain integers)
- `report low-stock [--out FILE]` — items at or below threshold; with `--out`, written as CSV
- `report valuation --out FILE` — CSV of stock value

Run tests: `PYTHONPATH=src python3 -m unittest discover -s tests`

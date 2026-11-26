# invtool

Small inventory tool. Store is a JSON file (`--store`, default `inventory.json`).

- `import FILE` — tab-separated `SKU  name  quantity  threshold  unit_cost`
- `reconcile FILE` — tab-separated `SKU  counted`; reports matches
- `report low-stock` — items at or below threshold
- `report valuation --out FILE` — CSV of stock value

Run tests: `PYTHONPATH=src python3 -m unittest discover -s tests`

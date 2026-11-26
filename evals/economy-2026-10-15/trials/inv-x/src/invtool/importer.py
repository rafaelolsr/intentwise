from . import store
from .parse import parse_grouped_quantity
from .validate import validate_sku


def import_lines(store_path, lines):
    items = store.load(store_path)
    imported = rejected = 0
    for line in lines:
        line = line.rstrip("\n")
        if not line.strip():
            continue
        try:
            sku, name, qty, threshold, cost = line.split("\t")
            validate_sku(sku)
            items[sku] = {
                "name": name,
                "quantity": parse_grouped_quantity(qty),
                "threshold": parse_grouped_quantity(threshold),
                "unit_cost": float(cost),
            }
        except ValueError:
            rejected += 1
            continue
        imported += 1
    store.save(store_path, items)
    return {"imported": imported, "rejected": rejected}

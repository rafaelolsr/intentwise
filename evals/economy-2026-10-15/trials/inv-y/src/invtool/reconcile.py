from . import store
from .parse import parse_quantity


def reconcile(store_path, lines):
    """Count sheets must hold plain integers; anything else is reported, not guessed."""
    items = store.load(store_path)
    matched = mismatched = unparseable = 0
    for line in lines:
        line = line.strip()
        if not line:
            continue
        sku, _, counted = line.partition("\t")
        try:
            counted_qty = parse_quantity(counted)
        except ValueError:
            unparseable += 1
            continue
        item = items.get(sku)
        if item is not None and item["quantity"] == counted_qty:
            matched += 1
        else:
            mismatched += 1
    return {"matched": matched, "mismatched": mismatched, "unparseable": unparseable}

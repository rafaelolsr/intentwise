import csv


def low_stock(items):
    return sorted(
        ((sku, item) for sku, item in items.items() if item["quantity"] <= item["threshold"]),
        key=lambda pair: pair[0],
    )


def valuation_rows(items):
    return [
        {
            "sku": sku,
            "name": item["name"],
            "quantity": item["quantity"],
            "value": f'{item["quantity"] * item["unit_cost"]:.2f}',
        }
        for sku, item in sorted(items.items())
    ]


def write_rows(path, rows, fieldnames):
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

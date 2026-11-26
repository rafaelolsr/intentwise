import re

_SKU = re.compile(r"^[A-Z]{3}-\d{4}$")


def validate_sku(sku):
    if not _SKU.match(sku):
        raise ValueError(f"invalid SKU: {sku!r}")
    return sku

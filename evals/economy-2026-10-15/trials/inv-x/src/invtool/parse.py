import re

_GROUPED = re.compile(r"[0-9]{1,3}(,[0-9]{3})+")


def parse_quantity(text):
    """Parse a non-negative whole number. Raises ValueError otherwise."""
    text = text.strip()
    if not text.isdigit():
        raise ValueError(f"invalid quantity: {text!r}")
    return int(text)


def parse_grouped_quantity(text):
    """Like parse_quantity, but also accepts thousands grouping such as 1,200."""
    stripped = text.strip()
    if _GROUPED.fullmatch(stripped):
        return int(stripped.replace(",", ""))
    return parse_quantity(text)

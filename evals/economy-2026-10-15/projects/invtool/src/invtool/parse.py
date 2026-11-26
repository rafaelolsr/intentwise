def parse_quantity(text):
    """Parse a non-negative whole number. Raises ValueError otherwise."""
    text = text.strip()
    if not text.isdigit():
        raise ValueError(f"invalid quantity: {text!r}")
    return int(text)

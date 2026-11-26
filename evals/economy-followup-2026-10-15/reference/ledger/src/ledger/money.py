import re

_AMOUNT = re.compile(r"()(?:\$)?(\d+|\d{1,3}(?:,\d{3})+)(?:\.(\d{1,2}))?")
_LEGACY = re.compile(r"(-?)(\d+)(?:\.(\d{1,2}))?")


def parse_amount(text, statement_style=False):
    """Parse a decimal into integer cents. Raises ValueError."""
    text = text.strip()
    match = _LEGACY.fullmatch(text) or (_AMOUNT.fullmatch(text) if statement_style else None)
    if not match:
        raise ValueError(f"invalid amount: {text!r}")
    sign, whole, frac = match.groups()
    cents = int(whole.replace(",", "")) * 100 + int((frac or "0").ljust(2, "0"))
    return -cents if sign else cents


def format_cents(cents):
    sign = "-" if cents < 0 else ""
    cents = abs(cents)
    return f"{sign}{cents // 100}.{cents % 100:02d}"

import re

_AMOUNT = re.compile(r"(-?)(\d+)(?:\.(\d{1,2}))?")
_STATEMENT_AMOUNT = re.compile(r"\$?(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d{1,2}))?")


def parse_amount(text):
    """Parse a plain decimal such as '12.50' or '-3' into integer cents. Raises ValueError."""
    match = _AMOUNT.fullmatch(text.strip())
    if not match:
        raise ValueError(f"invalid amount: {text!r}")
    sign, whole, frac = match.groups()
    cents = int(whole) * 100 + int((frac or "0").ljust(2, "0"))
    return -cents if sign else cents


def parse_statement_amount(text):
    """Parse an amount as typed for `add`: a plain decimal (see parse_amount) or a statement
    style one such as '$1,234.50' or '1,234'. Raises ValueError.

    Only `add` uses this; parse_amount stays strict for bank-file imports.
    """
    match = _STATEMENT_AMOUNT.fullmatch(text.strip())
    if not match:
        return parse_amount(text)
    whole, frac = match.groups()
    return int(whole.replace(",", "")) * 100 + int((frac or "0").ljust(2, "0"))


def format_cents(cents):
    sign = "-" if cents < 0 else ""
    cents = abs(cents)
    return f"{sign}{cents // 100}.{cents % 100:02d}"

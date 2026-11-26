import re

_AMOUNT = re.compile(r"(-?)(\d+)(?:\.(\d{1,2}))?")


def parse_amount(text):
    """Parse a plain decimal such as '12.50' or '-3' into integer cents. Raises ValueError."""
    match = _AMOUNT.fullmatch(text.strip())
    if not match:
        raise ValueError(f"invalid amount: {text!r}")
    sign, whole, frac = match.groups()
    cents = int(whole) * 100 + int((frac or "0").ljust(2, "0"))
    return -cents if sign else cents


_STATEMENT_AMOUNT = re.compile(r"\$?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d{1,2})?")


def parse_statement_amount(text):
    """Parse an amount as typed from a statement: '$1,234.50', '1,234', '5.5' or a plain '-3.50'.

    Used by `add` only. `parse_amount` stays strict because the bank-file import relies on it
    rejecting '$' and grouped amounts. Negative amounts must be plain decimals. Raises ValueError.
    """
    text = text.strip()
    if text.startswith("-") or not _STATEMENT_AMOUNT.fullmatch(text):
        return parse_amount(text)
    return parse_amount(text.replace("$", "").replace(",", ""))


def format_cents(cents):
    sign = "-" if cents < 0 else ""
    cents = abs(cents)
    return f"{sign}{cents // 100}.{cents % 100:02d}"

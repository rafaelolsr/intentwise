"""Small helpers that summarise Intentwise contract files (sandbox for the PR review loop)."""
from __future__ import annotations

import re
from pathlib import Path

from validate_contract import _mask_fenced_code


def count_sections(text: str) -> int:
    """Count level-2 headings in a contract."""
    return sum(1 for line in _mask_fenced_code(text).split("\n") if line.startswith("## "))


def first_checklist_items(text: str, limit: int = 3) -> list[str]:
    """Return up to `limit` checklist item texts, checked or not, in document order."""
    items = re.findall(r"^- \[[ xX]\] (.+)$", _mask_fenced_code(text), flags=re.MULTILINE)
    return items[: max(limit, 0)]


def read_contract(path: str | Path) -> str:
    """Return the contract text. Read errors propagate so callers can tell them from an empty file."""
    return Path(path).read_text(encoding="utf-8")


def completion_ratio(text: str) -> float:
    """Share of checked items, or 0.0 when the contract has no checklist."""
    visible = _mask_fenced_code(text)
    done = len(re.findall(r"^- \[[xX]\]", visible, flags=re.MULTILINE))
    total = len(re.findall(r"^- \[[ xX]\]", visible, flags=re.MULTILINE))
    return done / total if total else 0.0

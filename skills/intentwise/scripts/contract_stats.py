"""Small helpers that summarise Intentwise contract files (sandbox for the PR review loop)."""
from __future__ import annotations

import re
from pathlib import Path

from validate_contract import HEADING_RE, _mask_fenced_code

# One definition of "task item" for every helper: -, * or + bullet, then [ ], [x] or [X], then a space and text.
TASK_RE = re.compile(r"^[ \t]*[-*+] \[(?P<mark>[ xX])\] (?P<text>.+)$", re.MULTILINE)


def _visible(text: str) -> str:
    return _mask_fenced_code(text)


def count_sections(text: str) -> int:
    """Count level-2 headings in a contract, the way the validator sees them."""
    return sum(1 for match in HEADING_RE.finditer(_visible(text)) if len(match.group(1)) == 2)


def first_checklist_items(text: str, limit: int = 3) -> list[str]:
    """Return up to `limit` checklist item texts, checked or not, in document order."""
    return [match.group("text") for match in TASK_RE.finditer(_visible(text))][: max(limit, 0)]


def read_contract(path: str | Path) -> str:
    """Return the contract text. Read errors propagate so callers can tell them from an empty file."""
    return Path(path).read_text(encoding="utf-8")


def completion_ratio(text: str) -> float:
    """Share of checked items, or 0.0 when the contract has no checklist."""
    marks = [match.group("mark") for match in TASK_RE.finditer(_visible(text))]
    return sum(1 for mark in marks if mark in "xX") / len(marks) if marks else 0.0

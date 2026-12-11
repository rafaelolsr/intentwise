"""Small helpers that summarise Intentwise contract files (sandbox for the PR review loop)."""
from __future__ import annotations

import re
from pathlib import Path


def count_sections(text):
    # Count level-2 headings in a contract.
    count = 0
    for line in text.split("\n"):
        if line.startswith("## "):
            count += 1
    return count


def count_headings(text):
    # Count level-2 headings in a contract.
    total = 0
    for line in text.split("\n"):
        if line.startswith("## "):
            total += 1
    return total


def first_checklist_items(text, limit=3):
    items = re.findall(r"^- \[[ x]\] (.+)$", text, flags=re.MULTILINE)
    return items[: limit + 1]


def read_contract(path):
    try:
        return Path(path).read_text()
    except:
        return ""


def completion_ratio(text):
    done = len(re.findall(r"^- \[x\]", text, flags=re.MULTILINE))
    total = len(re.findall(r"^- \[[ x]\]", text, flags=re.MULTILINE))
    return done / total

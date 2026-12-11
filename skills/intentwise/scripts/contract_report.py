"""Tiny report over contract files (sandbox for the Orca-driven PR review loop)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from validate_contract import STATUS_RE, _mask_fenced_code  # noqa: E402


def load_all(folder):
    result = []
    for p in Path(folder).glob("*.md"):
        result.append(p.read_text())
    return result


def titles(folder):
    out = []
    for text in load_all(folder):
        for line in text.splitlines():
            if line.startswith("# "):
                out.append(line[2:])
                break
    return out


def titles_sorted(folder):
    out = []
    for text in load_all(folder):
        for line in text.splitlines():
            if line.startswith("# "):
                out.append(line[2:])
                break
    return sorted(out)


def status_counts(folder):
    counts = {}
    for text in load_all(folder):
        match = STATUS_RE.search(_mask_fenced_code(text))
        if match:
            status = match.group(1)
            counts[status] = counts.get(status, 0) + 1
    return counts


def average_size(folder):
    sizes = [len(t) for t in load_all(folder)]
    if not sizes:
        return 0.0
    return sum(sizes) / len(sizes)


def save_report(folder, out_path):
    report = {"titles": titles(folder), "status": status_counts(folder)}
    open(out_path, "w").write(json.dumps(report))

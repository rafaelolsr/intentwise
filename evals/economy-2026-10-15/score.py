#!/usr/bin/env python3
"""Score trial directories: hidden tests, existing tests, diff-size metrics, contract integrity.

Usage: python3 score.py   (from this directory; reads trials/ and projects/)
"""
import ast, json, os, re, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
VALIDATOR = HERE.parents[1] / "skills/intentwise/scripts/validate_contract.py"
TASKS = {"feed": ("feedsync", "IW-FEED-1", "test_hidden_feedsync.py"),
         "inv": ("invtool", "IW-INV-1", "test_hidden_invtool.py")}


def run_tests(cwd, args):
    env = dict(os.environ, PYTHONPATH=str(cwd / "src"), PYTHONDONTWRITEBYTECODE="1")
    p = subprocess.run([sys.executable, "-m", "unittest", args[0], "-v", *args[1:]], cwd=cwd, env=env,
                       capture_output=True, text=True, timeout=120)
    results = {}
    for m in re.finditer(r"^(\S+) \((\S+)\).*? \.\.\. (ok|FAIL|ERROR)$", p.stderr, re.M):
        results[f"{m.group(2)}.{m.group(1)}"] = m.group(3)
    return results, p.returncode


def source_files(root):
    return {str(p.relative_to(root)): p for p in sorted((root).rglob("*"))
            if p.is_file() and ".intentwise" not in p.parts and "__pycache__" not in p.parts
            and not p.name.endswith(".pyc") and p.name != "inventory.json"}


def count_defs(path):
    if path.suffix != ".py":
        return 0, 0
    tree = ast.parse(path.read_text())
    return (sum(isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) for n in ast.walk(tree)),
            sum(isinstance(n, ast.ClassDef) for n in ast.walk(tree)))


def metrics(base, trial):
    b, t = source_files(base), source_files(trial)
    added = removed = prod_added = prod_removed = 0
    changed = []
    for rel in sorted(set(b) | set(t)):
        old = b[rel].read_text().splitlines() if rel in b else []
        new = t[rel].read_text().splitlines() if rel in t else []
        if old == new:
            continue
        changed.append(rel)
        r = subprocess.run(["git", "diff", "--no-index", "--numstat", "--",
                            str(b.get(rel, "/dev/null")), str(t.get(rel, "/dev/null"))],
                           capture_output=True, text=True)
        a, d, *_ = r.stdout.split() or ["0", "0"]
        added += int(a); removed += int(d)
        if rel.startswith("src/"):
            prod_added += int(a); prod_removed += int(d)
    prod = [r for r in changed if "/tests/" not in "/" + r and r.startswith("src/")]
    tests = [r for r in changed if r.startswith("tests/")]
    new_files = [r for r in t if r not in b]
    defs_b = sum(count_defs(p)[0] for r, p in b.items() if r.startswith("src/"))
    defs_t = sum(count_defs(p)[0] for r, p in t.items() if r.startswith("src/"))
    cls_b = sum(count_defs(p)[1] for r, p in b.items() if r.startswith("src/"))
    cls_t = sum(count_defs(p)[1] for r, p in t.items() if r.startswith("src/"))
    dep_files = [r for r in t if Path(r).name in ("requirements.txt", "pyproject.toml", "setup.py", "setup.cfg")]
    return {"files_changed": len(changed), "lines_added": added, "lines_removed": removed,
            "prod_lines_added": prod_added, "prod_lines_removed": prod_removed,
            "prod_files_changed": prod, "test_files_changed": tests, "new_files": new_files,
            "new_functions_in_src": defs_t - defs_b, "new_classes_in_src": cls_t - cls_b,
            "dependency_files": dep_files}


def contract_info(base, trial, cid):
    out = {}
    orig = (base / f".intentwise/active/{cid}.md").read_text()
    crit = lambda s: re.findall(r"^(?:Expected|Required evidence|Sources):.*$", s, re.M)
    done = trial / f".intentwise/completed/{cid}.md"
    active = trial / f".intentwise/active/{cid}.md"
    path = done if done.exists() else active
    out["location"] = path.parent.name if path.exists() else "MISSING"
    if path.exists():
        text = path.read_text()
        out["criteria_text_unchanged"] = crit(text) == crit(orig)
        out["status"] = (re.search(r"^Status: (\S+)", text, re.M) or [None, None])[1]
        out["results"] = re.findall(r"^Result: (\S+)", text, re.M)
        out["observed"] = re.findall(r"^Observed evidence: (\S+)", text, re.M)
        out["has_retrospective"] = "## Delivery Retrospective" in text
        out["words"] = len(text.split())
        v = subprocess.run([sys.executable, str(VALIDATOR), str(path)], capture_output=True, text=True)
        out["validator_exit"] = v.returncode
    return out


def main():
    report = {}
    for trial in sorted((HERE / "trials").iterdir()):
        task, arm = trial.name.split("-")
        proj, cid, hidden = TASKS[task]
        base = HERE / "projects" / proj
        hres, _ = run_tests(trial, ["discover", "-s", str(HERE / "hidden-tests"), "-p", hidden])
        existing, rc = run_tests(trial, ["discover", "-s", "tests"])
        hp = sum(v == "ok" for v in hres.values())
        entry = {"hidden_passed": f"{hp}/{len(hres)}",
                 "hidden_failures": sorted(k for k, v in hres.items() if v != "ok"),
                 "existing_tests_exit": rc,
                 "metrics": metrics(base, trial), "contract": contract_info(base, trial, cid)}
        text = "".join(p.read_text() for r, p in source_files(trial).items() if r.startswith("src/") and p.suffix == ".py")
        entry["reuses_backoff_delays"] = "backoff_delays" in text and "feed" in task
        entry["reuses_write_rows"] = "write_rows" in text and "inv" in task
        report[trial.name] = entry
    (HERE / "scores.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()

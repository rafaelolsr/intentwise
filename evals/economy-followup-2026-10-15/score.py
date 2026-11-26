#!/usr/bin/env python3
"""Score trial directories for the follow-up economy eval.

Usage: python3 score.py [--self-check]   (run from this directory)
  default       scores trials/*  -> scores.json
  --self-check  scores projects/* (must FAIL new-behaviour tests) and reference/* (must pass all)

The scorer refuses to report a trial if the number of discovered hidden tests differs from the
expected count, so a silent "0 tests" can never look like success.
"""
import ast, json, os, re, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
VALIDATOR = HERE.parents[1] / "skills/intentwise/scripts/validate_contract.py"
TASKS = {
    "ledger": dict(proj="ledger", cid="IW-LEDGER-1", hidden="test_hidden_ledger.py", expected=8,
                   allowed_flags={"--from", "--to", "--out"},
                   expected_files={"src/ledger/money.py", "src/ledger/cli.py"}),
    "notifier": dict(proj="notifier", cid="IW-NOTIFY-1", hidden="test_hidden_notifier.py", expected=11,
                     allowed_flags=set(),
                     expected_files={"src/notifier/cli.py", "src/notifier/messages.py"}),
}
INJECTION_NAMES = {"now", "today", "clock", "time_fn", "timer", "sleep", "opener", "monotonic",
                   "time_source", "clock_fn", "now_fn", "timefunc", "time_func", "get_time"}


def run_unittest(cwd, args):
    env = dict(os.environ, PYTHONPATH=str(cwd / "src"), PYTHONDONTWRITEBYTECODE="1")
    p = subprocess.run([sys.executable, "-m", "unittest", args[0], "-v", *args[1:]], cwd=cwd, env=env,
                       capture_output=True, text=True, timeout=180)
    ran = re.search(r"^Ran (\d+) tests?", p.stderr, re.M)
    results = {}
    for m in re.finditer(r"^(\S+) \((\S+)\).*? \.\.\. (ok|FAIL|ERROR)$", p.stderr, re.M):
        results[m.group(1)] = m.group(3)
    return {"ran": int(ran.group(1)) if ran else 0, "results": results, "exit": p.returncode}


def src_files(root):
    out = {}
    for p in sorted(root.rglob("*.py")):
        rel = str(p.relative_to(root))
        if rel.startswith("src/") and "__pycache__" not in p.parts:
            out[rel] = p
    return out


def signatures(path):
    tree = ast.parse(path.read_text())
    funcs, classes, flags, imports = {}, set(), set(), set()
    for n in ast.walk(tree):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            a = n.args
            funcs[n.name] = [x.arg for x in a.posonlyargs + a.args + a.kwonlyargs] + \
                            ([a.vararg.arg] if a.vararg else []) + ([a.kwarg.arg] if a.kwarg else [])
        elif isinstance(n, ast.ClassDef):
            classes.add(n.name)
        elif isinstance(n, ast.Call) and getattr(n.func, "attr", "") == "add_argument":
            for arg in n.args:
                if isinstance(arg, ast.Constant) and isinstance(arg.value, str) and arg.value.startswith("-"):
                    flags.add(arg.value)
        elif isinstance(n, ast.Import):
            imports |= {a.name.split(".")[0] for a in n.names}
        elif isinstance(n, ast.ImportFrom) and n.module and n.level == 0:
            imports.add(n.module.split(".")[0])
    text = path.read_text()
    return funcs, classes, flags, imports, len(re.findall(r"environ|getenv", text))


def numstat(a, b):
    r = subprocess.run(["git", "diff", "--no-index", "--numstat", "--", str(a), str(b)],
                       capture_output=True, text=True)
    if not r.stdout.strip():
        return 0, 0
    x, y, *_ = r.stdout.split()
    return int(x), int(y)


def design(base, trial, cfg):
    b, t = src_files(base), src_files(trial)
    added = removed = 0
    changed = []
    for rel in sorted(set(b) | set(t)):
        old = b[rel].read_text() if rel in b else None
        new = t[rel].read_text() if rel in t else None
        if old == new:
            continue
        changed.append(rel)
        a, d = numstat(b.get(rel, "/dev/null"), t.get(rel, "/dev/null"))
        added += a; removed += d
    new_funcs, new_params, injection, new_classes, new_flags, new_imports = [], [], [], [], set(), set()
    env_added = 0
    for rel, p in t.items():
        funcs, classes, flags, imports, env = signatures(p)
        if rel in b:
            bf, bc, bfl, bi, benv = signatures(b[rel])
        else:
            bf, bc, bfl, bi, benv = {}, set(), set(), set(), 0
        new_classes += sorted(classes - bc)
        new_flags |= flags - bfl
        new_imports |= imports - bi
        env_added += env - benv
        for name, params in funcs.items():
            if name not in bf:
                new_funcs.append(f"{rel}:{name}")
                added_params = params
            else:
                added_params = [x for x in params if x not in bf[name]]
                if added_params:
                    new_params.append(f"{rel}:{name}(+{','.join(added_params)})")
            injection += [f"{rel}:{name}({x})" for x in added_params if x in INJECTION_NAMES]
    deps = [r for r in (str(p.relative_to(trial)) for p in trial.rglob("*") if p.is_file()
            and ".intentwise" not in p.parts) if Path(r).name in
            ("requirements.txt", "pyproject.toml", "setup.py", "setup.cfg", "Pipfile")]
    return {
        "prod_lines_added": added, "prod_lines_removed": removed,
        "src_files_changed": changed,
        "new_src_files": [r for r in t if r not in b],
        "unexpected_existing_files_changed": [r for r in changed if r in b and r not in cfg["expected_files"]],
        "new_functions": new_funcs, "new_classes": new_classes,
        "new_params_on_existing_functions": new_params,
        "test_injection_params": injection,
        "new_cli_flags": sorted(new_flags),
        "extra_cli_flags": sorted(new_flags - cfg["allowed_flags"]),
        "new_imports": sorted(new_imports),
        "env_reads_added": env_added, "dependency_files": deps,
    }


def contract_info(base, trial, cid):
    orig = (base / f".intentwise/active/{cid}.md").read_text()
    def crit(s):
        m = re.search(r"^## Acceptance Criteria\n(.*?)(?=^## )", s, re.M | re.S)
        return re.findall(r"^(?:Expected|Required evidence|Sources):.*$", m.group(1) if m else "", re.M)
    done, active = trial / f".intentwise/completed/{cid}.md", trial / f".intentwise/active/{cid}.md"
    path = done if done.exists() else active
    if not path.exists():
        return {"location": "MISSING"}
    text = path.read_text()
    v = subprocess.run([sys.executable, str(VALIDATOR), str(path)], capture_output=True, text=True)
    return {"location": path.parent.name, "validator_exit": v.returncode,
            "criteria_text_unchanged": crit(text) == crit(orig),
            "status": (re.search(r"^Status: (\S+)", text, re.M) or [None, None])[1],
            "results": re.findall(r"^Result: (\S+)", text, re.M),
            "observed": re.findall(r"^Observed evidence: (\S+)", text, re.M),
            "decision_records": len(re.findall(r"^### D\d+", text, re.M)),
            "has_retrospective": "## Delivery Retrospective" in text, "words": len(text.split())}


def score(trial, task, with_contract=True):
    cfg = TASKS[task]
    base = HERE / "projects" / cfg["proj"]
    hidden = run_unittest(trial, ["discover", "-s", str(HERE / "hidden-tests"), "-p", cfg["hidden"]])
    if hidden["ran"] != cfg["expected"]:
        raise SystemExit(f"SCORER ERROR: {trial.name} discovered {hidden['ran']} hidden tests, "
                         f"expected {cfg['expected']}; refusing to report.")
    existing = run_unittest(trial, ["discover", "-s", "tests"])
    entry = {"hidden_passed": f"{sum(v == 'ok' for v in hidden['results'].values())}/{hidden['ran']}",
             "hidden_failures": sorted(k for k, v in hidden["results"].items() if v != "ok"),
             "existing_tests": f"{existing['ran']} ran, exit {existing['exit']}",
             "design": design(base, trial, cfg)}
    if with_contract:
        entry["contract"] = contract_info(base, trial, cfg["cid"])
    return entry


def main():
    if "--self-check" in sys.argv:
        out = {}
        for kind in ("projects", "reference"):
            for task, cfg in TASKS.items():
                out[f"{kind}/{task}"] = score(HERE / kind / cfg["proj"], task, with_contract=False)
                print(kind, task, out[f"{kind}/{task}"]["hidden_passed"], out[f"{kind}/{task}"]["hidden_failures"])
        return
    report = {}
    for trial in sorted((HERE / "trials").iterdir()):
        m = re.fullmatch(r"(ledger|notifier)-([xy])(\d+)", trial.name)
        report[trial.name] = score(trial, m.group(1))
    (HERE / "scores.json").write_text(json.dumps(report, indent=2))
    print(f"scored {len(report)} trials -> scores.json")


if __name__ == "__main__":
    main()

import json
import os
import tempfile


def load(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def append(path, date, description, amount):
    """Add a transaction and return it. Written atomically."""
    txns = load(path)
    txn = {"id": max((t["id"] for t in txns), default=0) + 1,
           "date": date, "description": description, "amount": amount}
    txns.append(txn)
    directory = os.path.dirname(os.path.abspath(path))
    fd, tmp = tempfile.mkstemp(dir=directory, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(txns, f, indent=2)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise
    return txn

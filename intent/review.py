"""Review records and semantic comparisons live outside the expression interpreter."""
import json
from datetime import datetime, timezone
from pathlib import Path
from importlib.resources import files
from tempfile import NamedTemporaryFile

from .adapter import run_adapter
from .core import require, same


def record_path(c):
    return c.path.with_suffix(".approval.json")


def review(c):
    path = record_path(c)
    if not path.exists():
        return {"status": "pending"}
    record = json.loads(path.read_text(encoding="utf-8"))
    required = {"contract", "digest", "reviewer", "reviewed_at"}
    require(isinstance(record, dict) and set(record) == required and
            all(isinstance(v, str) and v.strip() for v in record.values()),
            f"invalid review record {path}")
    valid = record["digest"] == c.digest and record["contract"] == c.id
    return {**record, "status": "approved" if valid else "stale"}


def inspect(c, *, mutations=False, strict=False, require_approval=False):
    r = c.assess()
    r["review"] = review(c) if c.path is not None else {"status": "pending"}
    if mutations and not r["errors"]:
        r["mutations"] = list(c.challenge())
        count = sum(m["status"] == "survived" for m in r["mutations"])
        if count:
            r["warnings"].append(f"{count} changes escaped the examples. See challenge inputs.")
    r["blockers"] = []
    if r["review"]["status"] == "stale":
        r["blockers"].append("Contract changed since its last review. Review the new digest.")
    elif require_approval and r["review"]["status"] != "approved":
        r["blockers"].append("Approval required. Review this contract before approving it.")
    if strict and r["warnings"]:
        r["blockers"].append("Strict mode requires all warnings to be resolved.")
    r["ok"] = not r["errors"] and not r["blockers"]
    return r


def approve(c, reviewer, digest):
    require(reviewer.strip(), "reviewer may not be empty")
    require(digest == c.digest, f"expected the full reviewed digest shown by intent show {c.id}")
    r = inspect(c, mutations=True)
    require(not r["errors"] and not r["warnings"],
            f"resolve errors and warnings before approval. Run intent challenge {c.id}")
    record = {"contract": c.id, "digest": c.digest, "reviewer": reviewer.strip(),
              "reviewed_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    dest = record_path(c)
    with NamedTemporaryFile("w", dir=dest.parent, delete=False, encoding="utf-8") as f:
        json.dump(record, f, indent=2)
        f.write("\n")
    Path(f.name).replace(dest)
    return record


def diff(left, right):
    """A strictly typed union, avoiding Python's True == 1 key collision."""
    require(left.domain.keys() == right.domain.keys(), "input names differ. Align their names first.")
    keys = sorted(left.domain)

    def table(c):
        return {tuple((type(row[k]), row[k]) for k in keys): c.decide(row)[1] for row in c.inputs()}

    old, new = table(left), table(right)
    result = {"added": 0, "removed": 0, "changed": 0, "examples": [],
              "contract_changed": left.digest != right.digest}
    for key in dict.fromkeys([*old, *new]):
        if key in old and key in new and same(old[key], new[key]):
            continue
        kind = "added" if key not in old else "removed" if key not in new else "changed"
        result[kind] += 1
        if len(result["examples"]) < 5:
            result["examples"].append({"kind": kind, "input": dict(zip(keys, [v for _, v in key])),
                                       "before": old.get(key), "after": new.get(key)})
    result["ok"] = not result["examples"]
    return result


def compare_adapter(c, command, *, timeout=15):
    require(not c.assess()["errors"], f"fix {c.id} before compare. Run intent check {c.path}")
    rows = list(c.inputs())
    outputs = run_adapter(command, rows, timeout=timeout)
    return compare_values(c, outputs)


def compare_values(c, outputs):
    """Compare a complete set of returned scalars in contract enumeration order."""
    require(len(outputs) == c.size, f"{c.id} expected {c.size} responses, got {len(outputs)}")
    sample, failures = [], 0
    for row, actual in zip(c.inputs(), outputs):
        rule, expected = c.decide(row)
        if not same(expected, actual):
            failures += 1
            if len(sample) < 5:
                sample.append({"input": row, "expected": expected, "actual": actual, "rule": rule})
    result = {"contract": c.id, "digest": c.digest, "ok": not failures, "inputs": c.size,
              "mismatches": failures, "examples": sample}
    return result


def write_report(path, result):
    require(path.suffix.lower() == ".html", "report filename must end in .html")
    template = files("intent").joinpath("report.html").read_text(encoding="utf-8")
    # Keep the decimal digits of larger inputs intact in JavaScript. The JSON
    # export remains the authoritative typed representation.
    def for_browser(obj):
        if isinstance(obj, dict):
            return {k: for_browser(v) for k, v in obj.items()}
        if isinstance(obj, list):
            return [for_browser(v) for v in obj]
        if type(obj) is int and abs(obj) >= 2**53:
            return str(obj)
        return obj
    payload = json.dumps(for_browser(result), ensure_ascii=True).replace("<", r"\u003c")
    path.write_text(template.replace("/*__DATA__*/", payload), encoding="utf-8")

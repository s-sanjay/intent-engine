"""Run the same cases through a reference and a rewrite, with an optional external pin."""
import re

from .adapter import AdapterError, run_adapter
from .core import require, same


def _run(label, command, rows, timeout):
    try:
        return run_adapter(command, rows, timeout=timeout)
    except AdapterError as error:
        raise AdapterError(f"{label} program: {error}") from error


def verify(contract, new, *, old=None, pin=None, timeout=15):
    """A pin comes from the caller's trusted policy, never from the candidate's approval file."""
    require(old is not None or pin is not None, "supply --old, --pin, or both")
    result = {"contract": contract.id, "digest": contract.digest, "pin": pin, "ok": False,
              "inputs": contract.size, "ran": False, "examples": []}
    if pin is not None:
        require(re.fullmatch("[0-9a-f]{64}", pin), "--pin needs a full lowercase review digest")
        if pin != contract.digest:
            return {**result, "error": "Contract changed. The trusted pin does not match."}

    report = contract.assess()
    result["warnings"] = report["warnings"]
    if report["errors"]:
        return {**result, "error": report["issues"][0]["message"]}
    if pin is not None and report["warnings"]:
        return {**result, "error": report["warnings"][0]}

    rows = list(contract.inputs())
    before = _run("old", old, rows, timeout) if old is not None else None
    after = _run("new", new, rows, timeout)
    failures = {"new_vs_rule": 0}
    if before is not None:
        failures.update(old_vs_rule=0, old_vs_new=0)

    for index, (row, new_value) in enumerate(zip(rows, after, strict=True)):
        rule, expected = contract.decide(row)
        example = {"input": row, "rule": rule, "expected": expected, "new": new_value}
        wrong = not same(new_value, expected)
        failures["new_vs_rule"] += wrong
        if before is not None:
            old_value = before[index]
            example["old"] = old_value
            failures["old_vs_rule"] += not same(old_value, expected)
            failures["old_vs_new"] += not same(old_value, new_value)
            wrong = wrong or not same(old_value, expected)
        if wrong and len(result["examples"]) < 5:
            result["examples"].append(example)

    return {**result, "ok": not any(failures.values()), "ran": True, "mismatches": failures}

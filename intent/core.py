"""Compile one contract, enumerate its input domain and collect review evidence."""
from __future__ import annotations

import hashlib
import itertools
import json
import keyword
import math
import re
import tomllib
from dataclasses import dataclass, replace
from pathlib import Path

from .expressions import Expression, Value, compile_expr, comparison_mutations, arithmetic_mutations

MAX_CASES = 100_000
ID = re.compile(r"[A-Za-z][A-Za-z0-9_-]*(?:\.[A-Za-z0-9_-]+)*")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def same(a, b):
    return type(a) is type(b) and a == b


def scalar(x):
    return (type(x) is bool or type(x) is int and -(1 << 63) <= x < (1 << 64)
            or type(x) is str and len(x) <= 1024)


def fields(obj, required, context, extra=()):
    require(isinstance(obj, dict), f"{context} must be a table")
    missing = set(required) - obj.keys()
    unknown = obj.keys() - set(required) - set(extra)
    require(not missing, f"{context} missing {', '.join(sorted(missing))}")
    require(not unknown, f"{context} unknown field(s) {', '.join(sorted(unknown))}")


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def domain_values(name, spec):
    require(re.fullmatch("[a-zA-Z_][a-zA-Z0-9_]*", name)
            and not keyword.iskeyword(name) and name != "otherwise",
            f"invalid input name {name!r}")
    if isinstance(spec, dict):
        fields(spec, ["min", "max"], name)
        lo, hi = spec["min"], spec["max"]
        require(all(type(v) is int and scalar(v) for v in (lo, hi))
                and lo <= hi, f"{name} needs an inclusive integer range with min <= max")
        require(hi - lo < MAX_CASES, f"{name} exceeds {MAX_CASES:,} values")
        return range(lo, hi + 1)
    require(isinstance(spec, list) and spec and all(
        type(v) is type(spec[0]) and scalar(v) for v in spec),
        f"{name} needs a nonempty array of one scalar type or a min/max range")
    require(len(set(spec)) == len(spec), f"{name} has duplicate values")
    return tuple(spec)


@dataclass(frozen=True)
class Rule:
    id: str
    guard: Expression | None
    result: Expression


class Contract:
    def __init__(self, data, path=None):
        self.path = path
        self.data = data
        fields(data, ["schema", "id", "title", "source", "intent", "scope",
                      "domain", "rules", "examples"], "contract", ["questions"])
        require(same(data["schema"], 1), "expected schema = 1")
        for name in ("id", "title", "source", "intent", "scope"):
            require(nonempty(data[name]), f"{name} needs nonempty text")
        self.id = data["id"]
        require(ID.fullmatch(self.id), f"invalid contract id {self.id!r}")
        qs = data.get("questions", [])
        require(isinstance(qs, list) and all(map(nonempty, qs)),
                "questions must be an array of nonempty strings")
        domain = data["domain"]
        require(isinstance(domain, dict) and 0 < len(domain) <= 16,
                "declare 1 to 16 inputs in [domain]")
        self.domain = {k: domain_values(k, v) for k, v in domain.items()}
        self.size = math.prod(map(len, self.domain.values()))
        require(self.size <= MAX_CASES,
                f"{self.size:,} combinations exceed {MAX_CASES:,}. Split the domain into smaller contracts.")
        self.rules = []
        names = set(domain)
        require(isinstance(data["rules"], list) and data["rules"], "add at least one [[rules]]")
        for i, raw in enumerate(data["rules"]):
            fields(raw, ["id", "description", "when", "expect"], f"rules[{i}]")
            rid = raw["id"]
            require(all(nonempty(v) for v in raw.values()) and ID.fullmatch(rid),
                    f"rules[{i}] needs an id, description and two expressions as strings")
            require(not any(r.id == rid for r in self.rules), f"duplicate rule {rid}")
            fallback = raw["when"].strip() == "otherwise"
            require(not fallback or i == len(data["rules"]) - 1,
                    f"{rid} otherwise must come last")
            try:
                guard = None if fallback else compile_expr(raw["when"], names)
                self.rules.append(Rule(rid, guard, compile_expr(raw["expect"], names)))
            except ValueError as exc:
                raise ValueError(f"{rid} — {exc}") from exc
        self.examples = data["examples"]
        require(isinstance(self.examples, list) and self.examples, "add at least one [[examples]]")
        seen, points = set(), set()
        for i, ex in enumerate(self.examples):
            fields(ex, ["name", "input", "expected"], f"examples[{i}]")
            name = ex["name"]
            require(nonempty(name) and name not in seen, f"missing or duplicate example name {name!r}")
            require(scalar(ex["expected"]), f"{name} expected must be a scalar")
            self.validate(ex["input"], name)
            point = tuple(ex["input"][k] for k in self.domain)
            require(point not in points, f"{name} repeats an earlier example input")
            points.add(point)
            seen.add(name)
        canonical = json.dumps(data, sort_keys=True, separators=(",", ":"))
        self.digest = hashlib.sha256(("intent/1\n" + canonical).encode()).hexdigest()

    @classmethod
    def load(cls, path):
        path = Path(path)
        try:
            return cls(tomllib.loads(path.read_text(encoding="utf-8")), path)
        except ValueError as exc:
            raise ValueError(f"{path} — {exc}") from exc

    def validate(self, row, context="input"):
        fields(row, self.domain, context)
        for k, values in self.domain.items():
            require(type(row[k]) is type(values[0]) and row[k] in values,
                    f"{context} has {k}={row[k]!r} outside {self.data['domain'][k]}")

    def inputs(self):
        for point in itertools.product(*self.domain.values()):
            yield dict(zip(self.domain, point))

    def decide(self, row, rules=None) -> tuple[str, Value]:
        """Evaluate an already domain-checked row. Ordering never resolves conflicts."""
        match = None
        for rule in self.rules if rules is None else rules:
            if rule.guard is None:
                if match is None:
                    match = rule
                break
            try:
                applies = rule.guard(row)
            except ValueError as exc:
                raise ValueError(f"{rule.id} guard — {exc}") from exc
            require(type(applies) is bool, f"{rule.id} guard must return a boolean")
            if applies:
                if match:
                    raise ValueError(f"overlap between {match.id} and {rule.id}")
                match = rule
        if match is None:
            raise ValueError("gap — no rule matches")
        try:
            return match.id, match.result(row)
        except ValueError as exc:
            raise ValueError(f"{match.id} output — {exc}") from exc

    def assess(self):
        """Check every point and every named witness. Keep the first five diagnostics."""
        report = {**self.data, "digest": self.digest, "size": self.size,
                  "rules": [{**r, "inputs": 0, "witnesses": 0} for r in self.data["rules"]],
                  "examples": [], "issues": [], "errors": 0, "warnings": []}
        rules = {r["id"]: r for r in report["rules"]}

        def error(message, row=None):
            report["errors"] += 1
            if len(report["issues"]) < 5:
                report["issues"].append({"message": message, "input": row})

        result_type = None
        for row in self.inputs():
            try:
                rule, value = self.decide(row)
                rules[rule]["inputs"] += 1
                if result_type is None:
                    result_type = type(value)
                if type(value) is not result_type:
                    error(f"{rule} inconsistent output type, expected {result_type.__name__}", row)
            except ValueError as exc:
                error(str(exc), row)
        for ex in self.examples:
            try:
                rule, output = self.decide(ex["input"])
                ok = same(ex["expected"], output)
                if ok:
                    rules[rule]["witnesses"] += 1
                else:
                    error(f"{ex['name']} ({rule}) expected {ex['expected']!r}, got {output!r}", ex["input"])
                report["examples"].append({**ex, "rule": rule, "actual": output, "ok": ok})
            except ValueError as exc:
                report["examples"].append({**ex, "ok": False, "error": str(exc)})
        for r in rules.values():
            if not r["inputs"]:
                error(f"{r['id']} is unreachable in this domain")
            elif not r["witnesses"]:
                report["warnings"].append(f"{r['id']} has no passing example")
        report["warnings"].extend(self.data.get("questions", []))
        report["output_type"] = result_type.__name__ if result_type else None
        return report

    def mutations(self):
        """Yield single-edit alternatives without mutating any contract on disk."""
        for i, (raw, rule) in enumerate(zip(self.data["rules"], self.rules)):
            for key, attr in (("when", "guard"), ("expect", "result")):
                if key == "when" and rule.guard is None:
                    continue
                for src in itertools.chain(comparison_mutations(raw[key]), arithmetic_mutations(raw[key])):
                    changed = replace(rule, **{attr: compile_expr(src, set(self.domain))})
                    yield i, f"{key} = {src}", changed
            # Perturb the observable result, even if the expression is just a literal.
            def perturb(row, fn=rule.result):
                v = fn(row)
                if type(v) is bool:
                    return not v
                if type(v) is str:
                    return "" if v else "changed"
                return v ^ 1
            yield i, "alter output", replace(rule, result=perturb)

    def challenge(self):
        """Run only after a passing check. Surviving edits get a separating input."""
        for i, description, rule in self.mutations():
            rules = self.rules.copy()
            rules[i] = rule
            item = {"rule": rule.id, "change": description}

            def modified(row):
                try:
                    return self.decide(row, rules)[1]
                except ValueError:
                    return None

            for ex in self.examples:
                if not same(ex["expected"], modified(ex["input"])):
                    yield {**item, "status": "caught", "by": ex["name"]}
                    break
            else:
                for row in self.inputs():
                    original = self.decide(row)[1]
                    changed = modified(row)
                    if not same(original, changed):
                        yield {**item, "status": "survived", "input": row,
                               "original": original, "alternative": changed}
                        break
                else:
                    yield {**item, "status": "equivalent"}

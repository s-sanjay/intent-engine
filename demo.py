"""Exercise trusted local rewrites and optional upstream comparisons."""
import argparse
import json
import os
from pathlib import Path
import shutil
import sqlite3
import sys

from adapters.more_sqlite import QUERIES
from scripts.guide import read_guide
from intent import __version__
from intent.adapter import run_batch
from intent.cli import discover
from intent.review import compare_adapter, compare_values, inspect, write_report

PYTHON = sys.executable
SQLITE = f"SQLite {sqlite3.sqlite_version}"
ORIGINALS = {"lucene.fuzzy-edits", "kafka.key-partition", "postgres.int4-remainder",
             "tantivy.token-length"}
JAVA = {"lucene.minimum-should", "lucene.phrase-slop", "lucene.point-range", "lucene.latitude",
        "lucene.norm-length", "lucene.packed-bytes", "kafka.varint-size", "kafka.producer-sequence",
        "kafka.produce-format", "kafka.retry-delay", "kafka.quota", "kafka.topic-collision"}
POSTGRES = {"int4-remainder", "numeric-round", "width-bucket", "greatest-null", "null-distinct",
            "substring-length", "array-position", "jsonb-index", "date-bin", "series-count",
            "range-contains", "bpchar-equality", "split-part"}
TANTIVY = {"ascii-alnum", "ascii-fold", "english-stem", "filter-order", "lowercase",
           "ngrams", "simple-boundary", "stop-words", "whitespace"}


def record(report, name, outcome):
    report["runs"].append({"name": name, **outcome})
    print(f"  {report['id']} / {name}   {outcome['inputs']-outcome['mismatches']:,}/{outcome['inputs']:,}")
    if not outcome["ok"]:
        report["ok"] = False
        print("    First mismatch", outcome["examples"][0])


def compare_batch(cases, command, reports, label):
    """Start a VM once per group. Row order determines the slice for each contract."""
    rows = [{"slug": slug, "input": row} for slug, c in cases.items() for row in c.inputs()]
    if not rows:
        return
    values = run_batch(command, rows, timeout=120)
    start = 0
    for c in cases.values():
        result = compare_values(c, values[start:start + c.size])
        record(reports[c.id], label(c), result)
        start += c.size


def upstream(contracts, reports):
    ready = [c for c in contracts if reports[c.id]["ok"]]
    for c in ready:
        if c.id in {"kafka.key-partition", "lucene.fuzzy-edits"}:
            project = c.id.split(".")[0]
            label = ("Kafka 3.9 · Utils.toPositive + Java remainder" if project == "kafka"
                     else "Lucene 9.10 · FuzzyQuery.floatToEdits")
            cmd = [PYTHON, "adapters/upstream/upstream.py", project]
            record(reports[c.id], label, compare_adapter(c, cmd, timeout=60))
        if c.id == "tantivy.token-length":
            cmd = [PYTHON, "adapters/upstream/tantivy_reference.py"]
            record(reports[c.id], "Tantivy 0.22 · RemoveLongFilter", compare_adapter(c, cmd))
    compare_batch({c.id: c for c in ready if c.id in JAVA},
                  [PYTHON, "adapters/upstream/more_java.py"], reports,
                  lambda c: "Lucene 9.10" if c.id.startswith("lucene.") else "Kafka 3.9")
    directory = Path(".intent/pg")
    directory.mkdir(exist_ok=True, parents=True)
    script = directory / "more_postgres.mjs"
    shutil.copyfile("adapters/upstream/more_postgres.mjs", script)
    for project, names, cmd, label in [
        ("postgres", POSTGRES, ["node", str(script)], "PostgreSQL 17.5 · PGlite 0.3.14"),
        ("tantivy", TANTIVY, [PYTHON, "adapters/upstream/more_tantivy.py"], "Tantivy 0.22"),
    ]:
        cases = {c.id.split(".")[1]: c for c in ready if c.id in {f"{project}.{n}" for n in names}}
        compare_batch(cases, cmd, reports, lambda c: label)


def exercise(c, r, extended):
    project, _, slug = c.id.partition(".")
    commands = []
    if c.id == "sqlite.page-size":
        commands.append((SQLITE + " · generated headers + invalid sentinel",
                         [PYTHON, "adapters/sqlite_reference.py"]))
        if extended:
            commands.extend([("Node.js · arithmetic rewrite", ["node", "adapters/sqlite.mjs"]),
                             ("Zerolang · x86-64 decoder", [PYTHON, "adapters/zerolang/run.py"])])
            broken = compare_adapter(c, ["node", "adapters/sqlite.mjs", "--broken"], timeout=60)
            if broken["mismatches"] != 1 or broken["examples"][0] != {
                    "input": {"hi": 0, "lo": 1}, "rule": "PS1", "expected": 65536, "actual": 1}:
                raise ValueError("negative control did not isolate the special encoding")
            r["regression"] = broken["examples"][0]
    elif project == "sqlite" and slug in QUERIES:
        commands.append((SQLITE, [PYTHON, "adapters/more_sqlite.py", slug]))
    elif c.id in ORIGINALS:
        commands.append(("Python · local rewrite", [PYTHON, "adapters/rewrites.py", project]))
    elif c.id == "tantivy.whitespace":
        commands.append(("Python · compatible split", [PYTHON, "examples/whitespace.py"]))
    for name, cmd in commands:
        record(r, name, compare_adapter(c, cmd, timeout=60))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--extended", action="store_true", help="execute Node.js and Linux x86-64 code")
    p.add_argument("--upstream", action="store_true", help="also use pinned dependencies from docs/upstream.md")
    opts = p.parse_args()
    os.chdir(Path(__file__).resolve().parent)
    contracts = discover()
    reports = {}
    guide = read_guide(Path("docs/examples.md"))
    for c in contracts:
        r = inspect(c, mutations=True, strict=True)
        if c.path.as_posix() in guide:
            r["walkthrough"] = guide[c.path.as_posix()]
        reports[c.id] = r
        r["runs"] = []
        if r["ok"]:
            exercise(c, r, opts.extended)
        else:
            print("  Failed", c.id, r["issues"] or r["warnings"] or r["blockers"])
    if opts.upstream:
        upstream(contracts, reports)
    result = {"version": __version__, "ok": all(r["ok"] for r in reports.values()),
              "contracts": list(reports.values())}
    output = Path(".intent")
    output.mkdir(exist_ok=True)
    (output / "results.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    write_report(output / "report.html", result)
    compared = sum(bool(r["runs"]) for r in reports.values())
    print(f"\nCompared implementations for {compared}/{len(reports)} contracts."
          f" {len(reports)-compared} with contract checks only.")
    print("Open .intent/report.html to explore the evidence.")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError) as exc:
        raise SystemExit(str(exc)) from exc

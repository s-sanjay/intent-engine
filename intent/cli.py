"""Terminal UI for Intent. Only compare and verify launch programs."""
import argparse
import difflib
import json
import os
from pathlib import Path
from importlib.resources import files
import shlex
import sys

from . import __version__, demo
from .adapter import unique_keys
from .core import Contract, ID, require
from .verify import verify
from .review import approve, diff, inspect, write_report, compare_adapter


def parser():
    cli = argparse.ArgumentParser(prog="intent", description="Executable contracts for software rewrites.",
        epilog="Start with intent init my-project.limit or use intent list to find existing contracts.")
    cli.add_argument("--version", action="version", version=f"intent {__version__}")
    commands = cli.add_subparsers(dest="action", required=True, metavar="COMMAND")
    init = commands.add_parser("init", help="scaffold a draft contract, optionally from a Markdown file")
    init.add_argument("name", help="e.g. catalog.page-limit")
    init.add_argument("--from", dest="source", type=Path, metavar="INTENT.md")

    def command(name, help_text, many=False):
        p = commands.add_parser(name, help=help_text, description=help_text.capitalize())
        p.add_argument("target", **({"nargs": "?"} if many else {}),
                       help="contract ID, project prefix, directory or TOML path")
        p.add_argument("--json", action="store_true", help="produce machine-readable output")
        return p

    command("list", "find contracts", True)
    for name, desc in (("check", "check every input and every example"),
                       ("challenge", "mutate rules to find missing examples")):
        p = command(name, desc, True)
        p.add_argument("--strict", action="store_true", help="fail on warnings")
        p.add_argument("--require-approval", action="store_true")
        p.add_argument("--html", type=Path, metavar="REPORT.html", help="write an offline review report")
        if name == "challenge":
            p.add_argument("--rule", help="check a yes/no rule for integer x without a contract file")
            p.add_argument("--yes", nargs="+", type=int, metavar="X", help="examples that should return true")
            p.add_argument("--no", nargs="+", type=int, metavar="X", help="examples that should return false")
            p.epilog = ("Try intent challenge --rule 'x >= 50' --no 49 --yes 51. "
                        "Checks integers between the smallest and largest examples, inclusive.")
    command("show", "inspect the contract, evidence and review digest")
    p = command("explain", "explain one input, for example hi=0 lo=1")
    p.add_argument("pairs", nargs="*", metavar="NAME=VALUE")
    p.add_argument("--input-json", metavar="OBJECT",
                   help="supply the entire input as a JSON object instead of NAME=VALUE pairs")
    p = command("compare", "compare a trusted local adapter over all inputs")
    p.usage = "intent compare TARGET [--json] [--timeout SECONDS] -- PROGRAM [ARGS ...]"
    p.add_argument("--timeout", type=float, default=15)
    p = command("verify", "run the old and new programs on the same inputs and check the rule")
    p.add_argument("--old", metavar="COMMAND", help="reference command, optional with --pin")
    p.add_argument("--new", metavar="COMMAND", required=True, help="candidate command")
    p.add_argument("--pin", metavar="DIGEST", help="expected full digest from outside the proposed change")
    p.add_argument("--timeout", type=float, default=15, help="seconds per program")
    p = command("clarify", "challenge two interpretations and show inputs that distinguish them")
    p.add_argument("other", help="second contract ID or TOML path")
    p = command("diff", "compare the input domains and outputs of two specifications")
    p.add_argument("other", help="second contract or path")
    p = command("approve", "record a named human review against the full digest")
    p.add_argument("--reviewer", required=True)
    p.add_argument("--digest", required=True)
    p = commands.add_parser("export", help="export JSON Lines vectors or a portable JSON contract")
    p.add_argument("target")
    p.add_argument("--format", choices=["vectors", "contract"], default="vectors")
    tutorial = commands.add_parser(
        "demo", help="try an optional walkthrough with bundled examples",
        description="Compare two Python rewrites against a bundled contract. No files are created.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="\n".join(f"  {name:<10} {item.question}" for name, item in demo.DEMOS.items()),
    )
    tutorial.add_argument("project", nargs="?", choices=demo.DEMOS, default="tantivy")
    return cli


def discover(target=None):
    path = Path(target) if target else Path("contracts")
    if path.is_file():
        return [Contract.load(path)]
    direct = path.is_dir() and (not target or any(path.rglob("intent.toml")))
    root = path if direct else Path("contracts")
    found = {}
    for item in sorted(root.rglob("intent.toml")):
        c = Contract.load(item)
        require(c.id not in found, f"duplicate contract id {c.id} in {root}")
        found[c.id] = c
    require(found, "no contracts found. Run intent init my-project.limit or supply a TOML path.")
    if direct or not target:
        return list(found.values())
    if target in found:
        return [found[target]]
    candidates = [c for name, c in found.items() if name.startswith(target + ".")]
    closest = difflib.get_close_matches(target, list(found), n=1, cutoff=0.4)
    hint = f"Try {closest[0]}." if closest else "Run intent list."
    require(candidates, f"unknown contract {target!r}. {hint}")
    return candidates


def one(target):
    matches = discover(target)
    # Keep the original single-contract shortcuts for projects with a root intent.toml.
    roots = [c for c in matches if c.path == Path("contracts") / target / "intent.toml"]
    if len(roots) == 1:
        return roots[0]
    require(len(matches) == 1, "select one contract: " + ", ".join(c.id for c in matches))
    return matches[0]


def scaffold(args):
    require(ID.fullmatch(args.name), "use a name such as my-project.limit")
    path = Path("contracts").joinpath(*args.name.split("."), "intent.toml")
    for other in Path("contracts").rglob("intent.toml"):
        require(Contract.load(other).id != args.name, f"{args.name} already exists at {other}")
    template = files("intent").joinpath("template.toml").read_text(encoding="utf-8")
    text = template.replace("example.limit", args.name)
    if args.source:
        prose = args.source.read_text(encoding="utf-8").strip()
        require(prose, "empty intent document")
        text = "\n".join("intent = " + json.dumps(prose, ensure_ascii=False) if line.startswith("intent = ")
                         else "source = " + json.dumps(str(args.source), ensure_ascii=False)
                         if line.startswith("source = ") else line for line in text.splitlines()) + "\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as f:
        f.write(text)
    print(f"Created {path}\nReplace the example rules and resolve questions, then run intent check {args.name} --strict")


def inputs(c, pairs, input_json=None):
    if input_json is not None:
        require(not pairs, "use either NAME=VALUE pairs or --input-json")
        try:
            row = json.loads(input_json, object_pairs_hook=unique_keys)
        except RecursionError as exc:
            raise ValueError("input JSON is nested too deeply") from exc
        c.validate(row)
        return row
    require(pairs, "supply NAME=VALUE pairs or --input-json")
    row = {}
    for pair in pairs:
        name, sep, raw = pair.partition("=")
        require(sep and name in c.domain, f"expected NAME=VALUE for {', '.join(c.domain)}")
        require(name not in row, f"duplicate input {name}")
        if type(c.domain[name][0]) is str:
            row[name] = raw
        else:
            try:
                row[name] = json.loads(raw)
            except ValueError as exc:
                raise ValueError(f"{name} expects an integer or true/false") from exc
    c.validate(row)
    return row


def js(data):
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    # Keep JSON Lines and diagnostics intact in readers using Unicode line boundaries.
    return text.replace("\x85", r"\u0085").replace("\u2028", r"\u2028").replace("\u2029", r"\u2029")


def replay(name, row):
    # A process argument cannot contain NUL. Keep multiline values copyable too.
    if any(isinstance(v, str) and not v.isprintable() for v in row.values()):
        return shlex.join(["intent", "explain", name, "--input-json", js(row)])
    return shlex.join(["intent", "explain", name, *(f"{k}={v if type(v) is str else js(v)}"
                                                    for k, v in row.items())])


def replay_target(c, target):
    # An explicit path can point outside contracts/ or shadow a local ID.
    return str(c.path) if target and c.path.is_relative_to(target) else c.id


def details(r, target, verbose=False):
    label = "FAIL" if not r["ok"] else "WARN" if r["warnings"] else "PASS"
    if sys.stdout.isatty() and "NO_COLOR" not in os.environ:
        color = {"FAIL": 31, "WARN": 33, "PASS": 32}[label]
        label = f"\033[1;{color}m{label}\033[0m"
    print(f"  {label}  {r['id']:<28} {r['size']:>7,} inputs   {len(r['rules']):>2} rules"
          f"   {len(r['examples']):>2} examples   {r['review']['status']}")
    if verbose:
        print(f"\n{r['title']}\n{r['intent']}\n{r['scope']}\n{r['source']}\n")
        print("Inputs", js(r["domain"]))
        for rule in r["rules"]:
            print(f"  {rule['id']}  {rule['description']}\n      {rule['when']} → {rule['expect']}"
                  f"  ({rule['inputs']:,} inputs)")
        print("\nExamples")
        for ex in r["examples"]:
            print(f"  {'✓' if ex['ok'] else '✗'} {ex['name']}   {js(ex['input'])} → {js(ex['expected'])}")
        print(f"\nReview digest  {r['digest']}")
        if "reviewer" in r["review"]:
            print(f"Last review    {r['review']['reviewer']}  {r['review']['reviewed_at']}")
    for issue in r["issues"]:
        print("        ×", issue["message"])
        if issue["input"]:
            print("          ", replay(target, issue["input"]))
    if r["errors"] > len(r["issues"]):
        print(f"        … {r['errors'] - len(r['issues'])} additional errors")
    for message in r["warnings"] + r["blockers"]:
        print("        !", message)
    if "mutations" in r:
        items = r["mutations"]
        totals = [sum(m["status"] == k for m in items) for k in ("caught", "equivalent", "survived")]
        print("        {} changes caught   {} equivalent   {} survived".format(*totals))
        for m in items:
            if m["status"] == "survived":
                print(f"        {m['rule']}  {m['change']}   {js(m['input'])} → {js(m['original'])}"
                      f" vs {js(m['alternative']) if m['alternative'] is not None else 'invalid'}")
                print("          ", replay(target, m["input"]))
                print("        Check with the source before adding this case.")


def inline_rule(args):
    """Use the ordinary contract checker, with the example endpoints as bounds."""
    require(args.rule and not args.target, "supply --rule with --yes or --no instead of a contract path")
    require(not args.require_approval, "approval requires a saved contract")
    examples = [{"input": {"x": x}, "name": f"x={x}", "expected": expected}
                for expected, values in ((False, args.no), (True, args.yes)) for x in values or []]
    xs = [ex["input"]["x"] for ex in examples]
    require(len(xs) >= 2, "give at least two integer examples, e.g. --no 49 --yes 51")
    lo, hi = min(xs), max(xs)
    return Contract({
        "schema": 1, "id": "inline.rule", "title": "Check a yes/no rule",
        "source": "Command line", "intent": args.rule, "scope": f"Integers {lo} through {hi}",
        "domain": {"x": {"min": lo, "max": hi}},
        "rules": [{"id": "R1", "description": args.rule, "when": "otherwise", "expect": args.rule}],
        "examples": examples,
    })


def inline_summary(report):
    if report["errors"]:
        for issue in report["issues"]:
            print(issue["message"])
        return
    changes = [m for m in report["mutations"] if m["status"] == "survived"]
    if not changes:
        print(f"No missed changes found in the range tested. {report['scope']}.")
        return
    for m in changes:
        other = m["change"].removeprefix("expect = ")
        alternative = js(m["alternative"]) if m["alternative"] is not None else "invalid"
        print(f"Your examples fit both {report['intent']} and {other}.")
        print(f"Try x={m['input']['x']}. The first gives {js(m['original'])}, the second {alternative}.")


def suite(args):
    inline = args.action == "challenge" and any(v is not None for v in (args.rule, args.yes, args.no))
    contracts = [inline_rule(args)] if inline else discover(args.target)
    reports = [inspect(c, mutations=args.action == "challenge", strict=args.strict,
                       require_approval=args.require_approval) for c in contracts]
    result = {"version": __version__, "ok": all(r["ok"] for r in reports), "contracts": reports}
    if args.html:
        write_report(args.html, result)
    if args.json:
        print(js(result))
    elif inline:
        inline_summary(reports[0])
    else:
        print(f"\nIntent {__version__}   /   {args.action}\n")
        for c, r in zip(contracts, reports):
            details(r, replay_target(c, args.target))
        print(f"\n{sum(r['ok'] for r in reports)}/{len(reports)} contracts passed"
              f"   ·   {sum(r['size'] for r in reports):,} input combinations"
              f"   ·   {sum(len(r['examples']) for r in reports)} examples")
        if args.html:
            print(f"Report  {args.html}")
    return 0 if result["ok"] else 1


def compare(c, args, command):
    require(command, "add -- PROGRAM [ARGS ...] to run a trusted local adapter")
    result = compare_adapter(c, command, timeout=args.timeout)
    failures = result["mismatches"]
    sample = result["examples"]
    if args.json:
        print(js(result))
    else:
        print(f"{'FAIL' if failures else 'MATCH'}  {c.id}   {c.size - failures:,}/{c.size:,} outputs matched")
        target = replay_target(c, args.target)
        for ex in sample:
            print(f"  {ex['rule']}   {js(ex['input'])}   expected {js(ex['expected'])}, got {js(ex['actual'])}")
            print("  ", replay(target, ex["input"]))
    return int(bool(failures))


def verify_programs(c, args):
    new = shlex.split(args.new)
    old = shlex.split(args.old) if args.old is not None else None
    require(new and (old is None or old), "program commands cannot be empty")
    result = verify(c, new, old=old, pin=args.pin, timeout=args.timeout)
    if args.json:
        print(js(result))
    else:
        status = "PASS" if result["ok"] else "BLOCKED"
        print(f"{status}  {c.id}   {'pinned' if args.pin is not None else 'unpinned'}")
        if not result["ran"]:
            print(f"  {result['error']} No programs ran.")
            if args.pin is not None and args.pin != c.digest:
                print(f"  Expected {args.pin}\n  Received {c.digest}")
        else:
            for warning in result["warnings"]:
                print(f"  Warning: {warning}")
            for pair, count in result["mismatches"].items():
                print(f"  {pair.replace('_', ' '):<14}  {c.size - count:,}/{c.size:,} matched")
            for case in result["examples"]:
                prev = f"old {js(case['old'])}   " if "old" in case else ""
                print(f"  {js(case['input'])}   {prev}new {js(case['new'])}   rule {js(case['expected'])}")
                print("  ", replay(replay_target(c, args.target), case["input"]))
    return int(not result["ok"])


def clarify(left, args):
    right = one(args.other)
    checks = [inspect(c, mutations=True, strict=True) for c in (left, right)]
    delta = None if any(r["errors"] for r in checks) else diff(left, right)
    ok = all(r["ok"] for r in checks) and delta is not None and delta["ok"]
    if args.json:
        print(js({"ok": ok, "checks": checks, "difference": delta}))
    else:
        for c, r, target in zip((left, right), checks, (args.target, args.other)):
            details(r, replay_target(c, target))
        if delta is None:
            print("Fix the invalid rule before comparing interpretations.")
        elif delta["ok"]:
            print("Both readings agree on the declared inputs.")
        else:
            print(f"Two readings differ. {delta['changed']} changed, "
                  f"{delta['added']} added, {delta['removed']} removed.")
            for case in delta["examples"]:
                a = "outside domain" if case["kind"] == "added" else js(case["before"])
                b = "outside domain" if case["kind"] == "removed" else js(case["after"])
                print(f"  {js(case['input'])}   A → {a}   B → {b}")
            print("Which behavior should callers get? Check the source before deciding.")
    return int(not ok)


def execute(args, command):
    if args.action == "demo":
        return demo.run(args.project)
    if args.action == "init":
        scaffold(args)
        return 0
    if args.action in ("check", "challenge"):
        return suite(args)
    if args.action == "list":
        entries = [{"id": c.id, "title": c.data["title"], "path": str(c.path), "size": c.size}
                   for c in discover(args.target)]
        if args.json:
            print(js(entries))
        else:
            for item in entries:
                print(f"{item['id']:<27} {item['title']}  ·  {item['path']}")
        return 0
    c = one(args.target)
    if args.action == "verify":
        return verify_programs(c, args)
    if args.action == "clarify":
        return clarify(c, args)
    if args.action == "show":
        r = inspect(c)
        print(js(r)) if args.json else details(r, replay_target(c, args.target), verbose=True)
        return int(not r["ok"])
    if args.action == "explain":
        row = inputs(c, args.pairs, args.input_json)
        rule, output = c.decide(row)
        info = next(r for r in c.data["rules"] if r["id"] == rule)
        if args.json:
            print(js({"input": row, "output": output, "rule": info}))
        else:
            print(f"{c.id}   {js(row)} → {js(output)}\n  {rule}  {info['description']}"
                  f"\n  {info['when']} → {info['expect']}\n  {c.data['source']}")
        return 0
    if args.action == "approve":
        rec = approve(c, args.reviewer, args.digest)
        print(js(rec) if args.json else f"Recorded review of {c.id} by {rec['reviewer']}")
        return 0
    if args.action == "diff":
        # Diffs can be useful even before examples get updated.
        result = diff(c, one(args.other))
        if args.json:
            print(js(result))
        else:
            print(f"{result['added']:,} added   {result['removed']:,} removed   {result['changed']:,} changed outputs")
            for ex in result["examples"]:
                print(" ", js(ex))
            if result["ok"] and result["contract_changed"]:
                print("Contract content changed. Outputs agree on this domain.")
        return int(not result["ok"])
    if args.action == "export":
        require(not c.assess()["errors"], f"fix {c.id} before export. Run intent check {c.path}")
        if args.format == "contract":
            print(json.dumps(c.data, indent=2, ensure_ascii=False))
        else:
            for row in c.inputs():
                rule, expected = c.decide(row)
                print(js({"input": row, "expected": expected, "rule": rule}))
        return 0
    return compare(c, args, command)


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    command = []
    if argv[:1] == ["compare"] and "--" in argv:
        i = argv.index("--")
        argv, command = argv[:i], argv[i+1:]
    if not argv:
        if sys.stdout.isatty():
            print(files("intent").joinpath("logo.txt").read_text(encoding="utf-8"))
        print(f"Intent {__version__}  ·  Use Intent to")
        print("  Understand a rule    intent list  /  intent explain ID name=value")
        print("  Encode behavior      intent init project.rule")
        print("  Check a rewrite      intent verify ID --old 'OLD' --new 'NEW'")
        print("  Review a change      intent diff before.toml after.toml")
        print("\nRun intent --help for all commands.")
        return 0
    args = parser().parse_args(argv)
    try:
        return execute(args, command)
    except BrokenPipeError:
        return 0
    except (ValueError, OSError) as exc:
        if getattr(args, "json", False):
            print(js({"ok": False, "error": str(exc)}))
        else:
            print(f"intent: {exc}", file=sys.stderr)
        return 2

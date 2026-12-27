"""Check whether a proved Zero spec distinguishes the answers its examples demand."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def save(path, value):
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


def invoke(command, *flags):
    proc = subprocess.run([os.environ.get("ZERO", "zero"), "--experimental=prove",
                           command, *map(str, flags)], capture_output=True,
                          text=True, timeout=120)
    try:
        report = json.loads(proc.stdout)
    except ValueError:
        raise ValueError(f"zero {command} exited {proc.returncode}: "
                         f"{(proc.stderr or proc.stdout)[:400]}") from None
    require(isinstance(report, dict) and type(report.get("ok")) is bool and
            proc.returncode == (0 if report["ok"] else 1),
            f"invalid response from zero {command}")
    return report


def number(value):
    if type(value) is int:
        return value
    require(isinstance(value, str), "expected integer or integer string")
    return int(value, 16 if value.lower().startswith("0x") else 10)


def bits(value, width):
    """Use exact unsigned bit patterns even for signed sentinels and u64."""
    value %= 1 << width
    return value if value < 1 << 53 else hex(value)


def shape(spec, contract):
    abi = contract["abi"] if contract else spec
    require(len(abi["returns"]) == 1, "need one integer return value")
    result = abi["returns"][0]
    if contract:
        require(result["kind"] == "int", "need integer return")
        width, signed = result["width"], result["signed"]
    else:
        require(result["sort"] in ("u8", "u16", "u32", "u64"), "need unsigned integer sort")
        width, signed = int(result["sort"][1:]), False
    require(width in (8, 16, 32, 64), "unsupported width")
    low = -(1 << (width - 1)) if signed else 0
    high = (1 << (width - int(signed))) - 1
    if type(result.get("min")) is int:
        low = max(low, result["min"])
    if type(result.get("max")) is int:
        high = min(high, result["max"])
    return result["name"], width, low, high


def example(row, catalog, contract):
    if not catalog:
        return row["inputs"], row["expected"]
    require(contract and contract["memory"]["side_effect_class"] == "pure",
            "catalog adapter needs a pure contract")
    inputs = {}
    pointers = 0
    for p in contract["abi"]["params"]:
        name = p["name"]
        v = row["params"][name]
        if p["kind"] == "int":
            n = number(v)
            bound = 1 << (p["width"] - int(p["signed"]))
            require((-bound if p["signed"] else 0) <= n < bound, "input does not fit ABI")
            inputs[name] = bits(n, p["width"])
        else:
            require(p["kind"] == "ptr" and p["access"] == "read" and pointers == 0,
                    "catalog adapter supports one read-only pointer")
            pointers += 1
            data = bytes.fromhex(row["buffers"][v["buffer"]])
            require(v["offset"] == 0 and v["len"] == len(data),
                    "catalog adapter needs a whole buffer")
            inputs[name + "_hex"] = data.hex()
    return inputs, row["returns"]


def alternatives(inputs, value, low, high, limit):
    # Search small indices, boundaries and neighbors. Never mutate the input.
    sizes = [len(bytes.fromhex(v)) for k, v in inputs.items() if k.endswith("_hex")]
    end = min(limit, max(sizes, default=limit))
    pool = {-1, 0, 1, value - 1, value + 1, *range(end + 1)}
    for size in sizes:
        pool.update([size - 1, size])
    return sorted(v for v in pool if low <= v <= high and v != value)


def build_examples(data, spec, contract, limit):
    catalog = data.get("schema") == "zerolang-catalog-cases-v2"
    key, width, low, high = shape(spec, contract)
    rows = []
    for i, case in enumerate(data["cases"]):
        inputs, expected = example(case, catalog, contract)
        require(set(expected) == {key}, "need a single expected integer")
        value = number(expected[key])
        if low < 0 and 1 << (width - 1) <= value < 1 << width:
            value -= 1 << width
        require(low <= value <= high, "expected output outside return range")
        candidates = [value, *alternatives(inputs, value, low, high, limit)]
        require(len(candidates) >= 2, "no alternative in the return range")
        rows.append((case.get("name", str(i)), inputs, candidates))
    require(rows, "no cases")
    return rows


def ceiling_probe(spec):
    """Recognize the machine idiom (x + (2**k - 1)) >> k, then test its carry."""
    params = spec.get("params", [])
    if len(params) != 1 or len(spec.get("returns", [])) != 1:
        return None
    param, result = params[0], spec["returns"][0]
    sort = param.get("sort")
    if sort not in ("u8", "u16", "u32", "u64") or result["sort"] != sort:
        return None
    width = int(sort[1:])
    for clause in spec["ensures"]:
        if clause["op"] != "eq":
            continue
        left, expr = clause["a"], clause["b"]
        if left["op"] != "result":
            left, expr = expr, left
        if left != {"op": "result", "name": result["name"]} or expr["op"] != "lshr":
            continue
        add, shift = expr["a"], expr["b"]
        if add["op"] != "add" or shift["op"] != "lit":
            continue
        x, c = add["a"], add["b"]
        if c["op"] != "lit":
            x, c = c, x
        if x != {"op": "param", "name": param["name"]} or c["op"] != "lit":
            continue
        k = number(shift["v"])
        if 0 < k < width and number(c["v"]) == (1 << k) - 1:
            block = 1 << k
            first = (1 << width) - block + 1
            rounded = first // block + int(first % block != 0)
            return ("first carry", {param["name"]: bits(first, width)}, [rounded, 0])
    return None


def evaluate(flags, out, rows, key, width, automatic):
    probes = []
    for i, (_, inputs, candidates) in enumerate(rows):
        for j, v in enumerate(candidates):
            probes.append({"name": f"{i}.{j}", "inputs": inputs,
                           "expected": {key: bits(v, width)}})
    save(out / "probes.json", {"cases": probes})
    raw = invoke("spec-eval", *flags, "--cases", out / "probes.json")
    save(out / "evaluation.json", raw)
    outcomes = raw.get("cases", [])
    require(len(outcomes) == len(probes) and raw.get("code") in ("ok", "spec-eval-failed"),
            f"spec-eval refused cases: {raw.get('message')}")
    for probe, outcome in zip(probes, outcomes):
        require(probe["name"] == outcome["name"], "spec-eval reordered cases")
        require((outcome["code"] == "ok" and outcome["ok"] is True) or
                (outcome["code"] == "ensures-failed" and outcome["ok"] is False),
                f"cannot judge {probe['name']}: {outcome.get('message')}")

    results = []
    start = 0
    for name, inputs, candidates in rows:
        batch = outcomes[start:start + len(candidates)]
        start += len(batch)
        accepted = [v for v, r in zip(candidates, batch) if r["ok"]]
        if automatic:
            require(accepted == [0], "could not confirm the predicted carry")
            finding = "REVIEW_ROUNDING"
        elif not batch[0]["ok"]:
            finding = "EXAMPLE_REJECTED"
        elif len(accepted) > 1:
            finding = "ALTERNATIVE_ACCEPTED"
        else:
            finding = "NO_WITNESS"
        results.append({"name": name, "inputs": inputs, "return": key,
                        "expected": candidates[0], "accepted": accepted,
                        "tested": len(candidates), "status": finding})
    return results


def check(args, out):
    directory = args.bundle
    if directory:
        require(not any([args.spec, args.hex, args.contract, args.hints, args.func,
                         args.target, args.offset, args.length]),
                "use a catalog directory or explicit proof flags")
        args.spec = directory / "spec.json"
        args.contract = directory / "contract.json"
        args.cases = args.cases or directory / "tests/public.json"
        catalog = read(args.contract)
        require(catalog["target"] == "linux-x86_64", "automatic bundle mode needs x86-64")
        images = list((directory / "src/x86_64").glob("*.hex"))
        require(len(images) == 1, "expected one src/x86_64/*.hex")
        args.hex = images[0]
        hints = directory / "proof/x86_64/proof.json"
        if hints.exists():
            args.hints = hints
    require(args.spec and args.hex, "provide a catalog bundle or --spec and --hex")
    require(1 <= args.limit <= 256, "--limit must be between 1 and 256")
    require(bool(args.offset) == bool(args.length), "use --offset and --length together")
    files = {k: getattr(args, k) for k in ("spec", "contract", "hints", "hex", "cases")}

    def hashes():
        return {k: hashlib.sha256(p.read_bytes()).hexdigest() for k, p in files.items() if p}

    before = hashes()
    spec = read(args.spec)
    require(spec.get("schema") == "zerolang-spec-v1", "expected zerolang-spec-v1")
    contract = read(args.contract) if args.contract else None
    target = args.target or (contract and contract["target"]) or "linux-x86_64"
    flags = ["--spec", args.spec, "--target", target]
    if contract:
        flags += ["--contract", args.contract]
    code = ["--hex", args.hex]
    for field in ("hints", "func", "offset", "length"):
        if getattr(args, field):
            code.extend(["--" + field, getattr(args, field)])

    save(out / "inputs.json", before)
    proof = invoke("prove", *flags, *code, "--solver", "z3", "--no-cache")
    save(out / "receipt.json", proof)
    require(proof.get("ok") and proof.get("verdict") == "PROVED" and
            proof.get("proof_mode") == "full" and proof.get("solver") == "z3",
            f"zero prove: {proof.get('verdict', proof.get('code'))} {proof.get('message', '')}")
    if contract and contract.get("code_sha256"):
        require(proof["code_sha256"] == contract["code_sha256"], "contract/code mismatch")
    key, width, _, _ = shape(spec, contract)
    automatic = not args.cases
    if automatic:
        row = ceiling_probe(spec)
        require(row, "no recognized rounding rule, supply --cases")
        rows = [row]
    else:
        rows = build_examples(read(args.cases), spec, contract, args.limit)
    results = evaluate(flags, out, rows, key, width, automatic)
    require(hashes() == before, "inputs changed during the check")
    findings = sum(r["status"] != "NO_WITNESS" for r in results)
    constants = set.intersection(*(set(r["accepted"]) for r in results))
    surprising = [v for v in sorted(constants) if any(r["expected"] != v for r in results)]
    report = {"proof": proof["verdict"], "target": target,
              "spec_sha256": proof["spec_sha256"], "code_sha256": proof["code_sha256"],
              "basis": "ceil-division hypothesis" if automatic else "examples",
              "findings": findings, "cases": results,
              "constant_alternatives": [] if automatic else surprising}
    save(out / "report.json", report)
    return report


def describe(report):
    rows = report["cases"]
    n = report["findings"]
    print(f"zero prove  {report['proof']}  ({report['target']})")
    print(f"intent      {n}/{len(rows)} flagged  ({report['basis']})")
    for value in report["constant_alternatives"]:
        print(f"  Returning {value} every time satisfies the spec on all {len(rows)} examples.")
    for row in rows:
        if row["status"] == "NO_WITNESS":
            continue
        values = dict(row["inputs"])
        for k, value in list(values.items()):
            if k.endswith("_hex") and isinstance(value, str):
                values[k] = repr(bytes.fromhex(value))
        label = "ceil" if row["status"] == "REVIEW_ROUNDING" else "expected"
        print(f"  {row['status']}  {row['name']}  {values}")
        print(f"    {label} {row['expected']}   spec accepts {row['accepted']}")
    if not n:
        print("No alternative found among the values tested.")


def main():
    parser = argparse.ArgumentParser(prog="zero-intent", description=__doc__)
    cmd = parser.add_subparsers(required=True).add_parser("check", help="prove, then challenge")
    cmd.add_argument("bundle", type=Path, nargs="?", help="Zero x86-64 catalog directory")
    for flag in ("spec", "contract", "hex", "hints", "cases"):
        cmd.add_argument("--" + flag, type=Path)
    for flag in ("target", "func", "offset", "length"):
        cmd.add_argument("--" + flag)
    cmd.add_argument("--limit", type=int, default=32, help="highest small index to try (1..256)")
    cmd.add_argument("--evidence", type=Path, help="create a fresh directory for native JSON evidence")
    cmd.add_argument("--json", action="store_true", help="print the summary as JSON")
    args = parser.parse_args()
    try:
        with tempfile.TemporaryDirectory() as temp:
            if args.evidence:
                args.evidence.mkdir(parents=True, exist_ok=False)
            result = check(args, args.evidence or Path(temp))
        if args.json:
            print(json.dumps(result))
        else:
            describe(result)
        return 1 if result["findings"] else 0
    except (ValueError, OSError, KeyError, TypeError, AttributeError, subprocess.TimeoutExpired) as exc:
        print(f"zero-intent: inconclusive: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())

"""Offline comparison. Run python3 judge.py [candidate.cjs ...] or --inputs [row]."""
import hashlib
import json
import random
import shlex
import sqlite3
import subprocess
import sys
from collections import Counter
from pathlib import Path

SEED = 314159
HERE = Path(__file__).resolve().parent
REF = HERE / "original.py"


def corpus():
    rng = random.Random(SEED)
    rows = set()

    def add(obj, escaped=True):
        rows.add(json.dumps(obj, ensure_ascii=escaped, separators=(",", ":")).encode())

    def case(text, start=1, length=1, escaped=True):
        add(dict(text=text, start=start, length=length), escaped)

    for obj in (None, False, 1, "a", [], {}, {"text": None}, {"start": 1, "length": 1},
                {"text": "a", "length": 1}, {"text": "a", "start": 1},
                {"length": 2, "extra": [], "start": 1, "text": "abc"}):
        add(obj)
    for bad in (None, False, True, [], {}, "1", "", 1.25, -0.5):
        case("abc", bad, 10001)
        case("abc", -10001, bad)
        case("abc", bad)
        case("abc", 1, bad)
    for bad in (None, False, 1, [], {}, 0.25, "\ud800", "x\udfff", "\udbffx\udc00"):
        case(bad)
        case(bad, None, 10001)
    for x in (-9007199254740991, -10001, 10001, 9007199254740991):
        case("", x)
        case("abc", 1, x)

    texts = ("", "a", "abc", "01234567", "é漢字", "a😀b", "a\u0301𝄞", "👩🏽‍🚀🇿🇦",
             "\0", "\0xyz", "a\0bc", "ab\0", "😀\0🤍\0c", "\r\n\t\\\"\x85\u2028\u2029")
    for s in texts:
        n = len(s)
        bounds = sorted({sign * x for sign in (-1, 1)
                         for x in (0, 1, 2, 3, n-1, n, n+1, n+2, 9999, 10000)})
        for i in bounds:
            for j in bounds:
                case(s, i, j, (i+j) % 2 == 0)
    alphabet = "ab /\\\"\r\n\0éΩथ京\u0301\u200d\u2028\u2029\ufeff\uffff😀🚀🇦🏽\U0010ffff"
    for _ in range(6000):
        s = "".join(rng.choices(alphabet, k=rng.randint(1, 48)))
        case(s, rng.randint(-50, 50), rng.randint(-50, 50), rng.choice((True, False)))
    for s in ("a" * 10000 + "界", "🚀bé" * 3533, "字" * 9998 + "\0XYZ"):
        for i in (-10000, -1, 0, 1, 9999, 10000):
            for j in (-10000, 2, 10000):
                case(s, i, j, j == 2)
    return sorted(rows, key=lambda row: (len(row), row))


def unique_object(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate output key")
    return obj


def run(cmd, rows):
    batch = b"\n".join(rows) + b"\n"
    try:
        p = subprocess.run(cmd, input=batch, capture_output=True, timeout=30)
        if p.returncode:
            raise ValueError(f"exit {p.returncode}, stderr {p.stderr[-400:]!r}")
        lines = p.stdout.removesuffix(b"\n").split(b"\n") if p.stdout else []
        if len(lines) != len(rows):
            raise ValueError(f"{len(lines)} output lines for {len(rows)} inputs")
        result = []
        for index, line in enumerate(lines, 1):
            try:
                result.append(json.loads(line.decode("utf-8"), object_pairs_hook=unique_object))
            except ValueError as exc:
                raise ValueError(f"output line {index}: {exc}") from exc
        return result
    except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
        print(f"{cmd[-1]} execution error: {exc}")
        print(f"Replay: python3 judge.py --inputs | {shlex.join(cmd)}")
        return None


def main(args):
    rows = corpus()
    if args[:1] == ["--inputs"]:
        selected = [rows[int(args[1])-1]] if len(args) > 1 else rows
        sys.stdout.buffer.write(b"\n".join(selected) + b"\n")
        return 0
    truth = run([sys.executable, str(REF)], rows)
    if truth is None:
        return 2
    digest = hashlib.sha256(b"\n".join(rows) + b"\n").hexdigest()
    print(f"SQLite {sqlite3.sqlite_version}, seed {SEED}, {len(rows)} inputs, sha256 {digest}")
    print("Reference", dict(Counter(item.get("error", "output") for item in truth)))
    status = 0
    for path in args:
        actual = run(["node", path], rows)
        if actual is None:
            status = 2
            continue
        diff = [i for i, got in enumerate(actual) if got != truth[i]]
        print(f"{path} matched {len(rows)-len(diff)}/{len(rows)}, mismatches {len(diff)}")
        if diff:
            status = max(status, 1)
            i = diff[0]
            print(f"Shortest failing input, row {i+1}: python3 judge.py --inputs {i+1} | node {shlex.quote(path)}")
            print("Input", rows[i][:256].decode(errors="replace"))
            print("Expected", json.dumps(truth[i])[:256], "got", json.dumps(actual[i])[:256])
    return status


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

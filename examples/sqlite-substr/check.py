#!/usr/bin/env python3
"""Compare a Node JSON-lines program to SQLite's three-argument substr(TEXT, …)."""

import argparse
import json
import random
import sqlite3
import subprocess
import sys
from collections import Counter
from itertools import product
from pathlib import Path


def cases():
    """Yield (group, text, start, length) in a fixed order."""
    samples = (
        "", "x", "ab", "abc", "abcdef", "0123456789", "   ",
        '"\\/\r\n\t', "café", "e\u0301té", "β猫한글", "👋", "A🦊B",
        "👩🏾\u200d🔬!", "🇮🇳🇮🇹", "a\u2028b\u2029c", "שָׁלוֹם",
        "\0", "a\0bc", "🦊é\0猫🎵",
    )
    for text in samples:
        group = "nul" if "\0" in text else "grid"
        bound = len(text) + 2
        positions = [*range(-bound, bound + 1), -10000, 10000]
        for start, length in product(positions, repeat=2):
            yield group, text, start, length

    rng = random.Random(72541)
    alphabet = "abc0123é\u0301한猫ब🙂🍏\u200d\ufe0f\t\n "
    for _ in range(12000):
        size = rng.randint(4, 96)
        text = "".join(rng.choices(alphabet, k=size))
        # Keep most coordinates close enough to the string to produce a slice.
        bound = rng.choice((size, size + 3, 2 * size, 10000))
        start = rng.randint(-bound, bound)
        length = rng.randint(-bound, bound)
        yield "random", text, start, length

    text = "a😊b界" * 2500 + "!"
    for start, length in product((-10000, -1, 0, 1, 10000), (-10000, -2, 1, 10000)):
        yield "long", text, start, length


def short(value):
    return ascii(value) if len(value) <= 60 else f"{ascii(value[:60])}… ({len(value)} chars)"


def check(program, escaped):
    tests = list(cases())
    payload = "".join(
        json.dumps(dict(text=text, start=start, length=length), ensure_ascii=escaped) + "\n"
        for _, text, start, length in tests
    )
    result = subprocess.run(
        ["node", str(program.resolve())], input=payload.encode(), stdout=subprocess.PIPE,
        check=True, timeout=60,
    )
    # U+2028 and U+2029 are legal inside a JSON string. Split only at LF.
    lines = result.stdout.removesuffix(b"\n").split(b"\n") if result.stdout else []
    if len(lines) != len(tests):
        raise ValueError(f"expected {len(tests)} JSON lines, got {len(lines)}")

    db = sqlite3.connect(":memory:")
    counts, failures = Counter(), Counter()
    for i, ((group, text, start, length), line) in enumerate(zip(tests, lines), 1):
        try:
            actual = json.loads(line.decode("utf-8"))["output"]
            if not isinstance(actual, str):
                raise TypeError("output must be a string")
        except (ValueError, KeyError, TypeError) as exc:
            raise ValueError(f"invalid output on line {i}: {exc}") from exc
        expected, = db.execute("SELECT substr(?, ?, ?)", (text, start, length)).fetchone()
        counts[group] += 1
        if actual != expected:
            failures[group] += 1
            if failures[group] <= 3:
                print(f"{group} line {i}: substr({short(text)}, {start}, {length})"
                      f" expected {short(expected)}, got {short(actual)}")
    db.close()

    total = len(tests)
    failed = sum(failures.values())
    print(f"SQLite {sqlite3.sqlite_version}: {total - failed}/{total} passed, {failed} mismatches")
    for group, count in counts.items():
        print(f"  {group}: {count - failures[group]}/{count} passed")
    return int(failed > 0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("program", type=Path, help="path to the candidate .cjs file")
    parser.add_argument("--escaped", action="store_true", help="escape non-ASCII text on input")
    args = parser.parse_args()
    try:
        sys.exit(check(args.program, args.escaped))
    except (OSError, subprocess.SubprocessError, ValueError) as error:
        print(f"check failed: {error}", file=sys.stderr)
        sys.exit(2)

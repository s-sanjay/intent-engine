"""Supplement Intent's small domain with repeatable direct SQLite comparisons."""
import json
import random
import sqlite3
import subprocess
import sys
from itertools import islice, product
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SEED = 74152
SAMPLES = [
    "", "\0", "x\0y", "🪲", "naïve", "😀e\u0301", "एक\u200d🙂",
    "\r\n\b\f\t\\\"\x85\u2028\u2029", "α\0β𐀀", "👩🏾\u200d🚀",
    "a\ufeffb\uffff\U0010ffff", "𝄞\n👨\u200d👧\u200d👦", "🏴‍☠️"
]


def axes():
    # Cover each allowed integer on both axes without claiming all pairs.
    for i in range(-10000, 10001):
        yield "𝄞é日xy\x00z", i, -i if i != 0 else 3
        yield "👩🏾\u200d🚀a🛸", -2 if i < 0 else 2, i


def varied():
    rng = random.Random(SEED)
    common = "\x00ab \r\n😀\u200d\u0301\ufe0f\u20ac\U0010ffff"
    for _ in range(10000):
        def scalar():
            if rng.randrange(3) == 0:
                return rng.choice(common)
            k = rng.randrange(0x110000 - 0x800)
            return chr(k if k < 0xd800 else k + 0x800)
        s = ''.join(scalar() for _ in range(rng.randrange(101)))
        bound = len(s.split('\0', 1)[0]) + 4
        def offset():
            return rng.randint(-bound, bound) if rng.randrange(5) else rng.randint(-10000, 10000)
        yield s, offset(), offset()


def compare(batch):
    payload = b''.join((json.dumps(dict(text=t, start=s, length=l), ensure_ascii=False) + '\n').encode()
                       for t, s, l in batch)
    outs = []
    for cmd in [[sys.executable, "original.py"], ["node", "candidate.cjs"]]:
        data = subprocess.run(cmd, cwd=ROOT, input=payload, stdout=subprocess.PIPE, check=True, timeout=60).stdout
        rows = data.split(b'\n')
        if rows[-1] or len(rows) != len(batch) + 1:
            raise ValueError(f"Incorrect line count for {cmd}")
        outs.append([json.loads(row) for row in rows[:-1]])
    for (t, s, l), expected, actual in zip(batch, *outs, strict=True):
        if expected != actual:
            yield dict(input=dict(text=t, start=s, length=l), expected=expected, actual=actual)


def run():
    long_text = "💡a漢\u0301" * 5001
    offsets = [-10000, -9999, -2, -1, 0, 1, 2, 9999, 10000]
    groups = {
        "line_break_regressions": (iter([("A\u2028B", 2, 1), ("A\u2029B", 2, 1)]), 2),
        "short_grid": (product(SAMPLES, range(-16, 17), range(-16, 17)), 2048),
        "axes": (axes(), 2048),
        "random": (varied(), 2048),
        "long": (product([long_text, long_text[:9999] + '\0' + long_text], offsets, offsets), 16),
    }
    counts = {}
    failures = []
    for group, (cases, size) in groups.items():
        counts[group] = 0
        while batch := list(islice(cases, size)):
            counts[group] += len(batch)
            failures.extend(compare(batch))
    result = dict(python=sys.version.split()[0], sqlite=sqlite3.sqlite_version,
                  node=subprocess.check_output(["node", "--version"], text=True).strip(),
                  seed=SEED, inputs=sum(counts.values()), counts=counts,
                  mismatches=len(failures), examples=failures[:10])
    print(json.dumps(result))
    return bool(failures)


if __name__ == "__main__":
    sys.exit(run())

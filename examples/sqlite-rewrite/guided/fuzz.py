"""Deterministic differential test. Run in this directory with Python 3."""
import json
import random
import subprocess
import sys
from collections import Counter
from itertools import batched, product
from pathlib import Path

SEED = 20261227
MAX = 2**53 - 1
LIMITS = [-MAX, -10001, -10000, -9999, -1, 0, 1, 9999, 10000, 10001, MAX]
TEXTS = ['', '\0', 'a', 'α🌵e\u0301', 'a\0b', '👩\u200d💻', '\r\n\u0085\u2028\u2029', '\ud800', '\udfff']
BAD = [None, True, False, [], {}, {'x': 2}, '', '1', 0.5, -1.5, 1e-300]
REGRESSIONS = Path('regressions.jsonl')


def case(t, a, n):
    return dict(text=t, start=a, length=n)


def corpus(rng, count):
    axis = sorted(set(LIMITS + list(range(-7, 8))))
    for t, a, n in product(TEXTS, axis, axis):
        yield case(t, a, n)
    # Exercise every Unicode scalar in output except the terminator. Feed lone
    # surrogates separately so the decoder cannot join them into valid pairs.
    for lo, hi in [(1, 0xd800), (0xe000, 0x110000)]:
        for i in range(lo, hi, 4096):
            yield case(''.join(map(chr, range(i, min(i+4096, hi)))), 1, 4096)
    for i in range(0xd800, 0xe000):
        yield case(chr(i), 1, 1)
    for _ in range(count):
        t = ''.join(rng.choice([chr(rng.randrange(0x110000)), rng.choice(TEXTS[:7])])
                    for _ in range(rng.randrange(26)))
        def index():
            return rng.choice([rng.randint(-len(t)-2, len(t)+2), rng.choice(axis),
                               rng.randint(-10000, 10000)])
        row = case(t, index(), index())
        mode = rng.randrange(12)
        key = rng.choice(list(row))
        if mode == 0:
            row = rng.choice(BAD)
        elif mode == 1:
            del row[key]
        elif mode == 2:
            row[key] = rng.choice(BAD)
        elif mode == 3:
            row.update(text=rng.choice(TEXTS), extra=1, __proto__=[])
        elif mode == 4:
            row.update(text=rng.choice(['', 'abc', t + '\0suffix', t + '\udabc']))
        yield row


def encode(row, escaped):
    try:
        return json.dumps(row, ensure_ascii=escaped, separators=(',', ':')).encode()
    except UnicodeEncodeError:
        return json.dumps(row, separators=(',', ':')).encode()


def run(command, data):
    proc = subprocess.run(command, input=data, stdout=subprocess.PIPE, check=True, timeout=30)
    lines = proc.stdout.removesuffix(b'\n').split(b'\n')
    assert len(lines) == data.count(b'\n'), command
    return [json.loads(line) for line in lines]


def compare(rows, port, escaped):
    data = b''.join(encode(r, escaped) + b'\n' for r in rows)
    return zip(run(['python3', '../original.py'], data), run(['node', port], data), strict=True)


def reductions(row):
    if not isinstance(row, dict):
        if row is not None:
            yield None
        return
    for k, v in row.items():
        yield {key: x for key, x in row.items() if key != k}
        if isinstance(v, str):
            for width in range(len(v), 0, -1):
                for i in range(len(v) - width + 1):
                    yield {**row, k: v[:i] + v[i+width:]}
        elif type(v) is int:
            for i in range(min(abs(v), 10002)):
                yield {**row, k: i if v > 0 else -i}
        elif v is not None:
            yield {**row, k: None}


def minimize(row, port, escaped, expected, actual):
    # Keep the failure category stable while deleting fields/text and reducing numbers.
    category = lambda obj: obj.get('error', 'output')
    target = (category(expected), category(actual))
    while True:
        for group in batched(reductions(row), 256):
            for test, (a, b) in zip(group, compare(group, port, escaped)):
                if a != b and (category(a), category(b)) == target:
                    row, expected, actual = test, a, b
                    break
            else:
                continue
            break
        else:
            return dict(row=row, escaped=escaped, expected=expected, actual=actual)


def main(port, count):
    saved = [json.loads(line) for line in REGRESSIONS.read_bytes().splitlines()] if REGRESSIONS.exists() else []
    for item in saved:
        a, b = next(compare([item['row']], port, item['escaped']))
        assert a == b == item['expected'], item
    totals = Counter()
    failures = 0
    for i, rows in enumerate(batched(corpus(random.Random(SEED), count), 2048)):
        escaped = i % 2 == 0
        for row, (a, b) in zip(rows, compare(rows, port, escaped)):
            totals[a.get('error', 'output')] += 1
            if a != b:
                failures += 1
                item = minimize(row, port, escaped, a, b)
                if item not in saved:
                    print('Which result is right?', json.dumps(item))
                    with REGRESSIONS.open('a') as file:
                        print(json.dumps(item), file=file)
                    saved.append(item)
    print(port, 'seed', SEED, 'random', count, 'total', totals.total(), dict(totals),
          'mismatches', failures, 'regressions', len(saved))
    return bool(failures)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else 'candidate.cjs',
                  int(sys.argv[2]) if len(sys.argv) > 2 else 30000))

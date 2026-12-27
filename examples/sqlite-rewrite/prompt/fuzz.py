"""Run from this directory with python3 fuzz.py [port.cjs] [seed] [random count]."""
import itertools
import json
from pathlib import Path
import random
import subprocess
import sys

# Optional replay mode skips reduction and never appends to the saved examples.
count_only = '--count-only' in sys.argv
if count_only:
    sys.argv.remove('--count-only')
port = sys.argv[1] if len(sys.argv) > 1 else 'candidate.cjs'
seed = int(sys.argv[2]) if len(sys.argv) > 2 else 1729
count = int(sys.argv[3]) if len(sys.argv) > 3 else 20000
rng = random.Random(seed)
saved = Path('regressions.jsonl')
fields = ('text', 'start', 'length')


def encode(obj):
    return json.dumps(obj, separators=(',', ':'))


def inputs():
    if saved.exists():
        for line in saved.read_text().splitlines():
            yield json.loads(line)['input']
    edges = [-2**53+1, -10001, -10000, -9999, -5, -2, -1, 0, 1, 2, 5,
             9999, 10000, 10001, 2**53-1]
    texts = ['', 'a', 'abcd', 'a\0bc', '\0', 'e\u0301', '👩🏽‍🚀', '漢字', '\ufeff\n\r"\\']
    for args in itertools.product(texts, edges, edges):
        yield encode(dict(zip(fields, args)))
    for token in ['1.0000000000000001', '-1e-400', '9007199254740991.1']:
        for key in fields[1:]:
            yield '{"text":"abc","start":1,"length":1}'.replace('"' + key + '":1', '"' + key + '":' + token)
    # Repeat the first block without the leading NUL, which ends SQLite text.
    yield encode(dict(text=''.join(map(chr, range(1, 4096))), start=1, length=4095))
    for text in texts + ['\u0085\u2028\u2029\u007f\ufffe\uffff\U0010ffff']:
        yield json.dumps(dict(text=text, start=1, length=10000), ensure_ascii=False)
    # Cover all Unicode blocks, plus every lone surrogate.
    for lo, hi in [(0, 0xd800), (0xe000, 0x110000)]:
        for i in range(lo, hi, 4096):
            text = ''.join(map(chr, range(i, min(i + 4096, hi))))
            yield encode(dict(text=text, start=1, length=len(text)))
            yield encode(dict(text=text, start=-1, length=-2))
    for c in range(0xd800, 0xe000):
        yield encode(dict(text=chr(c), start=1, length=1))
    for i in (9999, 10000, 10001, 20001):
        for start, length in [(10000, 3), (-10000, -3), (0, 10000), (-1, -10000)]:
            yield encode(dict(text='🐈' * i, start=start, length=length))
    bad = [None, True, False, 1.5, -0.25, [], {}, '1', [1], {'a': 0}, '\ud800', '\udfff']
    for _ in range(count):
        text = ''.join(rng.choice(texts + [chr(rng.randrange(0x110000)), 'x'])
                       for _ in range(rng.randrange(12)))
        def index():
            n = len(text)
            return rng.choice(edges + [rng.randint(-n-2, n+2)]*12 +
                              [rng.randint(-10000, 10000)]*3 + [n, n+1, -n])
        obj = dict(text=text, start=index(), length=index())
        for _ in range(rng.choice([0, 0, 0, 1, 2])):
            key = rng.choice(fields + ('other',))
            if rng.randrange(5):
                obj[key] = rng.choice(bad + [0, rng.random()])
            else:
                obj.pop(key, None)
        if rng.randrange(15) == 0:
            obj = rng.choice(bad + [0, ''])
        yield encode(obj)


def compare(lines):
    payload = ('\n'.join(lines) + '\n').encode()
    ref = subprocess.check_output([sys.executable, '../original.py'], input=payload)
    assert ref.endswith(b'\n')
    js = subprocess.run(['node', port], input=payload, capture_output=True)
    if js.returncode:
        if len(lines) == 1:
            yield lines[0], ref[:-1].decode(), f'exit {js.returncode}'
            return
        split = len(lines) // 2
        yield from compare(lines[:split])
        yield from compare(lines[split:])
        return
    assert js.stdout.endswith(b'\n')
    for line, expected, actual in zip(lines, ref[:-1].split(b'\n'), js.stdout[:-1].split(b'\n'), strict=True):
        if expected != actual:
            yield line, expected.decode(), actual.decode()


def reductions(line):
    for c in set(line):
        yield json.dumps(c, ensure_ascii=False)
        yield json.dumps(dict(text=c, start=0, length=0), ensure_ascii=False, separators=(',', ':'))
    obj = json.loads(line)
    if not isinstance(obj, dict):
        return
    for key, value in obj.items():
        yield encode({k: v for k, v in obj.items() if k != key})
        for simpler in [None, '', 0, 1, -1, 10000, 10001, -10000, -10001]:
            yield encode({**obj, key: simpler})
        if isinstance(value, str):
            size = len(value)
            while size:
                for i in range(0, len(value), size):
                    yield encode({**obj, key: value[:i] + value[i+size:]})
                size //= 2


def minimize(diff):
    def kind(result):
        return tuple(s if s.startswith('exit ') else json.loads(s).get('error', 'output') for s in result[1:])
    def rank(s):
        return len(s), s
    while True:
        smaller = sorted({s for s in reductions(diff[0]) if rank(s) < rank(diff[0])}, key=rank)
        better = next((d for d in compare(smaller) if kind(d) == kind(diff)), None) if smaller else None
        if not better:
            return diff
        diff = better


cases = list(inputs())
failures = list(compare(cases))
print(f'{port} seed={seed} cases={len(cases)} differences={len(failures)}')
if count_only:
    sys.exit(bool(failures))
seen = set(saved.read_text().splitlines()) if saved.exists() else set()
for failure in failures:
    line, expected, actual = minimize(failure)
    record = encode(dict(input=line, reference=expected, port=actual))
    print(record, 'Which behavior is right?')
    if record not in seen:
        with saved.open('a') as f:
            print(record, file=f)
        seen.add(record)
sys.exit(bool(failures))

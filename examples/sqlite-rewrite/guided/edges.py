"""Fixed probes outside the contract. Compare the complete JSON Lines bytes."""
import json
import subprocess

tests = [
    (None, {'error': 'shape'}),
    ({'text': None, 'length': False}, {'error': 'shape'}),
    ({'text': 0, 'start': False, 'length': 99999}, {'error': 'text'}),
    ({'text': 'a\0\udfff', 'start': 1, 'length': 1}, {'error': 'text'}),
    ({'text': 'a', 'start': False, 'length': 10001}, {'error': 'integer'}),
    ({'text': 'a', 'start': -10001, 'length': 0}, {'error': 'range'}),
    ({'text': 'a🌵e\u0301\0Z', 'start': -1, 'length': -2}, {'output': '🌵e'}),
    ({'text': 'abc', 'start': 5, 'length': -2}, {'output': 'c'}),
    ({'text': 'abc', 'start': -5, 'length': 3}, {'output': 'a'}),
    ({'text': 'abc', 'start': 0, 'length': 2}, {'output': 'a'}),
    ({'text': '🌏' * 9999 + 'x', 'start': 10000, 'length': 1}, {'output': 'x'}),
    ({'text': 'x' + '🌏' * 9999, 'start': -10000, 'length': 1}, {'output': 'x'}),
    ({'text': '\u2028\u2029\x85\t\r\n', 'start': 1, 'length': 9, 'extra': []},
     {'output': '\u2028\u2029\x85\t\r\n'}),
]
lines, results = [], []
for row, expected in tests:
    for escaped in (True, False):
        try:
            lines.append(json.dumps(row, ensure_ascii=escaped).encode())
        except UnicodeEncodeError:  # A lone surrogate must be escaped.
            continue
        results.append(expected)
for number in [b'1.00000000000000001', b'1e-400', b'-9999.99999999999999999']:
    lines.append(b'{"text":"abc","length":2,"start":' + number + b'}')
    results.append({'error': 'integer'})

for command in (['python3', '../original.py'], ['node', 'candidate.cjs']):
    data = b'\n'.join(lines)  # final record has no trailing LF
    actual = subprocess.check_output(command, input=data).split(b'\n')
    assert actual.pop() == b''
    for i, (line, expected) in enumerate(zip(actual, results, strict=True)):
        assert line == json.dumps(expected).encode(), (command, i, line, expected)
    print(command[1], len(results), 'exact lines matched')

import os
import sys
import unittest

from intent.adapter import AdapterError, run_adapter


def python(code):
    return [sys.executable, "-B", "-c", code]


def emit(data):
    return python(f"import sys; sys.stdout.buffer.write({data!r})")


class AdapterTests(unittest.TestCase):
    def test_round_trip_flat_inputs(self):
        command = python("""\
import json, sys
for line in sys.stdin.buffer:
    row = json.loads(line)
    assert set(row) == {"x"}
    print(json.dumps({"output": row["x"]}, ensure_ascii=False))
""")
        values = [True, -4, "水\nx\u2028y", False, 2**64 - 1, ""]
        outputs = run_adapter(command, [{"x": x} for x in values])
        self.assertEqual(outputs, values)
        self.assertIs(outputs[0], True)
        self.assertIs(outputs[3], False)

    def test_framing(self):
        self.assertEqual(run_adapter(emit(b""), []), [])
        lines = b'{"output":1}\r\n{"output":2}'
        self.assertEqual(run_adapter(emit(lines), [{}, {}]), [1, 2])
        with self.assertRaisesRegex(AdapterError, "missing.*line 2.*'id': 9"):
            run_adapter(emit(b'{"output":1}\n'), [{}, {"id": 9}])
        with self.assertRaisesRegex(AdapterError, "extra.*line 3"):
            run_adapter(emit(lines + b"\n\n"), [{}, {}])

    def test_malformed_output(self):
        for data in (
            b'{"output":2,"output":3}', b'{"output":1,"error":"bad"}',
            b'{"output":1,"other":2}', b'{"error":42}', b'{"output":0.1}',
            b'{"output":NaN}', b'{"output":1e9}', b'{"output":null}',
            b'{"output":[]}', b'{"output":{}}', b'{"output":"\xff"}',
            b'{"output":1}{}', b'[]', b'0', b'\n', b'garbage',
        ):
            with self.subTest(data=data), self.assertRaisesRegex(AdapterError, "line 1"):
                run_adapter(emit(data), [{}])

    def test_error_diagnostics(self):
        command = python("""\
import sys
print('{"output":true}')
print('{"error":"unsupported"}')
print("detail", file=sys.stderr)
""")
        with self.assertRaisesRegex(AdapterError, r"line 2.*'x': 5.*unsupported.*\nstderr: detail"):
            run_adapter(command, [{"x": 1}, {"x": 5}])

    def test_cwd_and_literal_arguments(self):
        cwd = python("import json, os; print(json.dumps({'output': os.getcwd()}))")
        self.assertEqual(run_adapter(cwd, [{}]), [os.getcwd()])
        command = python("import json, sys; print(json.dumps({'output': sys.argv[1]}))")
        value = "$HOME * ;"
        self.assertEqual(run_adapter(command + [value], [{}]), [value])

    def test_process_failures(self):
        with self.assertRaisesRegex(AdapterError, "status 8\nstderr: oops"):
            run_adapter(python("import sys; print('oops', file=sys.stderr); sys.exit(8)"), [])
        with self.assertRaisesRegex(AdapterError, "timed out"):
            run_adapter(python("import time; time.sleep(10)"), [{}], timeout=0.1)
        with self.assertRaisesRegex(AdapterError, "cannot run"):
            run_adapter(["./nonexistent-test-adapter"], [])

    def test_invalid_inputs(self):
        for row in ({"x": 2.5}, {"x": {}}, {"x": []}, {5: "x"}, []):
            with self.subTest(row=row), self.assertRaisesRegex(AdapterError, "input 1"):
                run_adapter(emit(b""), [row])

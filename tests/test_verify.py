import io
import json
import shlex
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory

from intent.cli import main
from intent.core import Contract


RULE = """\
schema = 1
id = "test.sign"
title = "Check the sign"
intent = "Decide whether zero qualifies."
source = "Test fixture"
scope = "Three signed inputs"
[domain]
n = [-1, 0, 1]
[[rules]]
id = "sign"
description = "Compare against zero"
when = "otherwise"
expect = "n >= 0"
[[examples]]
name = "Zero"
input = { n = 0 }
expected = true
"""


def adapter(log, expression):
    # Record the actual wire bytes, including whether the process started.
    script = f"""
import json, sys
with open(sys.argv[1], 'wb') as log:
    for line in sys.stdin.buffer:
        log.write(line)
        n = json.loads(line)['n']
        print(json.dumps({{'output': {expression}}}))
"""
    return shlex.join([sys.executable, "-B", "-c", script, str(log)])


class VerifyCLI(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.path = self.root / "test rule.toml"
        self.path.write_text(RULE)
        self.pin = Contract.load(self.path).digest
        self.old_log = self.root / "old inputs"
        self.new_log = self.root / "new inputs"
        self.old = adapter(self.old_log, "n >= 0")
        self.new = adapter(self.new_log, "not n < 0")

    def cli(self, action, *args, status=0, human=False):
        argv = [action, str(self.path), *args]
        if not human:
            argv.append("--json")
        with redirect_stdout(io.StringIO()) as output:
            code = main(argv)
        text = output.getvalue()
        self.assertEqual(code, status, text)
        return text if human else json.loads(text)

    def test_same_inputs_in_order_and_pin_without_reference(self):
        result = self.cli("verify", "--old", self.old, "--new", self.new, "--pin", self.pin)
        self.assertTrue(result["ok"])
        self.assertEqual(self.old_log.read_bytes(), self.new_log.read_bytes())
        self.assertEqual([json.loads(line) for line in self.old_log.read_bytes().splitlines()],
                         [{"n": -1}, {"n": 0}, {"n": 1}])
        pinned = self.cli("verify", "--new", self.new, "--pin", self.pin)
        self.assertEqual(pinned["mismatches"], {"new_vs_rule": 0})

    def test_disagreements_include_shared_mistakes_and_types(self):
        for old, new, counts in [
            ("n >= 0", "n > 0", (0, 1, 1)),
            ("n > 0", "n >= 0", (1, 0, 1)),
            ("n > 0", "n > 0", (1, 1, 0)),
            ("n >= 0", "int(n >= 0)", (0, 3, 3)),
        ]:
            with self.subTest(old=old, new=new):
                result = self.cli("verify", "--old", adapter(self.old_log, old),
                                  "--new", adapter(self.new_log, new), status=1)
                self.assertFalse(result["ok"])
                self.assertEqual(result["mismatches"], {
                    "old_vs_rule": counts[0], "new_vs_rule": counts[1], "old_vs_new": counts[2]})
                if counts[1] <= 1:
                    self.assertEqual(result["examples"], [{
                        "input": {"n": 0}, "rule": "sign", "expected": True,
                        "old": not counts[0], "new": not counts[1]}])

    def test_untrusted_local_record_cannot_replace_pin(self):
        self.path.write_text(RULE.replace("Test fixture", "Revised policy"))
        changed = Contract.load(self.path)
        self.path.with_suffix(".approval.json").write_text(json.dumps({
            "contract": changed.id, "digest": changed.digest, "reviewer": "Fixture",
            "reviewed_at": "2000-01-01T00:00:00Z"}))
        result = self.cli("verify", "--old", self.old, "--new", self.new, "--pin", self.pin, status=1)
        self.assertFalse(result["ran"])
        self.assertEqual((result["pin"], result["digest"]), (self.pin, changed.digest))
        self.assertFalse(self.old_log.exists() or self.new_log.exists())

    def test_missing_reference_and_invalid_options_never_run(self):
        for args in [
            ["--new", self.new],
            ["--new", self.new, "--pin", ""],
            ["--new", self.new, "--pin", "a" * 63],
            ["--new", self.new, "--pin", "A" * 64],
            ["--new", self.new, "--old", " "],
            ["--new", "", "--old", self.old],
        ]:
            with self.subTest(args=args):
                result = self.cli("verify", *args, status=2)
                self.assertIn("error", result)
                self.assertFalse(self.old_log.exists() or self.new_log.exists())

    def test_questions_block_pinned_verification_and_surface_unpinned(self):
        self.path.write_text('questions = ["Include zero?"]\n' + RULE)
        pin = Contract.load(self.path).digest
        blocked = self.cli("verify", "--pin", pin, "--new", self.new, status=1)
        self.assertFalse(blocked["ran"])
        self.assertFalse(self.new_log.exists())
        args = ["--old", self.old, "--new", self.new]
        self.assertIn("Include zero?", self.cli("verify", *args)["warnings"])
        self.assertIn("Include zero?", self.cli("verify", *args, human=True))

    def test_clarify_distinguishes_disagreement_invalid_and_equivalent_rules(self):
        other = self.root / "other.toml"
        args = ["clarify", str(other)]
        alternative = RULE.replace("n >= 0", "n > 0")
        other.write_text(alternative.replace("expected = true", "expected = false"))
        result = self.cli(*args, status=1)
        self.assertTrue(all(check["ok"] for check in result["checks"]))
        self.assertEqual(result["difference"]["examples"], [
            {"input": {"n": 0}, "kind": "changed", "before": True, "after": False}])
        self.assertIn('{"n":0}', self.cli(*args, status=1, human=True))
        other.write_text(alternative)
        invalid = self.cli(*args, status=1)
        self.assertGreater(invalid["checks"][1]["errors"], 0)
        self.assertIsNone(invalid["difference"])
        other.write_text(RULE.replace("n >= 0", "0 <= n"))
        self.assertTrue(self.cli(*args)["ok"])

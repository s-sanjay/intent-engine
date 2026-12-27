"""Replay the exact text contracts against SQLite and the JavaScript port."""
from collections import Counter
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

from intent.core import Contract
from intent.review import compare_adapter, inspect

EXAMPLE = Path(__file__).resolve().parents[1] / "examples/sqlite-substr"


class SubstrTests(unittest.TestCase):
    def test_five_sqlite_examples_catch_seven_surviving_mutations(self):
        contract = Contract.load(EXAMPLE / "intent.toml")
        additions = {(-2, 0), (0, 3), (0, 4), (-2, 2), (4, -1)}

        def added(row):
            return row["text"] == "abc" and (row["start"], row["length"]) in additions

        original = [ex for ex in contract.examples if not added(ex["input"])]
        self.assertEqual(len(original), 30)
        before = Contract(dict(contract.data, examples=original))
        changes = Counter(m["status"] for m in before.challenge())
        self.assertEqual(changes, {"caught": 64, "equivalent": 18, "survived": 7})

    def test_reference_and_contracts(self):
        for name, count in [("intent.toml", 1445), ("separators.toml", 2)]:
            with self.subTest(contract=name):
                contract = Contract.load(EXAMPLE / name)
                self.assertEqual(contract.size, count)
                result = inspect(contract, mutations=True, strict=True)
                self.assertTrue(result["ok"], result["warnings"] + result["issues"])
                if name == "intent.toml":
                    changes = Counter(m["status"] for m in result["mutations"])
                    self.assertEqual(changes, {"caught": 71, "equivalent": 18})
                comparison = compare_adapter(contract, [sys.executable, str(EXAMPLE / "original.py")])
                self.assertTrue(comparison["ok"], comparison["examples"])

    @unittest.skipUnless(shutil.which("node"), "JavaScript port requires Node.js")
    def test_port(self):
        for name in ("intent.toml", "separators.toml"):
            with self.subTest(contract=name):
                contract = Contract.load(EXAMPLE / name)
                result = compare_adapter(contract, ["node", str(EXAMPLE / "candidate.cjs")])
                self.assertTrue(result["ok"], result["examples"])

    @unittest.skipUnless(shutil.which("node"), "JavaScript port requires Node.js")
    def test_independent_cases(self):
        for flags in ([], ["--escaped"]):
            with self.subTest(flags=flags):
                result = subprocess.run([sys.executable, str(EXAMPLE / "check.py"),
                                         str(EXAMPLE / "candidate.cjs"), *flags],
                                        text=True, capture_output=True, timeout=90)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertIn("16824/16824 passed", result.stdout)

"""Test discovery and blocking behavior in an isolated Git repository."""
import contextlib
import io
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import zero_intent as cli


class CatalogGate(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(os.chdir, Path.cwd())
        os.chdir(tmp.name)
        cli.git("init", "-q")
        self.existing = Path("catalog/path/example@0")
        (self.existing / "tests").mkdir(parents=True)
        (self.existing / "spec.json").write_text("{}")
        (self.existing / "tests/public.json").write_text('{"version": 1}')
        cli.git("add", ".")
        cli.git("-c", "user.name=Test", "-c", "user.email=test@example.org",
                "-c", "commit.gpgsign=false", "commit", "-qm", "base")

    def run_gate(self, *args):
        stream = io.StringIO()
        with patch.object(sys, "argv", ["zero-intent", "ci", "--base", "HEAD", *args]), \
                contextlib.redirect_stdout(stream), contextlib.redirect_stderr(stream):
            return cli.main(), stream.getvalue()

    def test_new_changed_and_unrelated(self):
        Path("README.md").write_text("unrelated")
        self.assertEqual(cli.changed_bundles("HEAD")[1], [])
        new_bundle = Path("catalog/path-arm64/new@0")
        new_bundle.mkdir(parents=True)
        (new_bundle / "spec.json").write_text("{}")
        self.assertEqual(cli.changed_bundles("HEAD")[1], [(new_bundle, False)])
        cli.git("add", "catalog")
        (self.existing / "contract.json").write_text("{}")
        (self.existing / "tests/public.json").write_text('{"version": 2}')
        self.assertEqual(cli.changed_bundles("HEAD")[1],
                         [(self.existing, True), (new_bundle, False)])

    def test_missing_base_or_deleted_spec_cannot_pass(self):
        with self.assertRaises(ValueError):
            cli.changed_bundles("nonexistent")
        (self.existing / "spec.json").unlink()
        self.assertEqual(self.run_gate()[0], 2)

    def test_no_changed_specs_needs_no_prover(self):
        with patch.object(cli, "check") as review:
            code, message = self.run_gate()
        self.assertEqual(code, 0)
        self.assertIn("No changed catalog", message)
        review.assert_not_called()

    def test_original_cases_still_block_when_changed(self):
        (self.existing / "tests/public.json").write_text('{"version": 2}')
        seen = []

        def review(args, out):
            seen.append(json.loads(args.cases.read_text())["version"])
            return {"findings": int(seen[-1] == 1)}

        with patch.object(cli, "check", side_effect=review), patch.object(cli, "describe"):
            self.assertEqual(self.run_gate()[0], 1)
        self.assertEqual(seen, [2, 1])

    def test_error_wins_and_other_bundles_still_run(self):
        (self.existing / "spec.json").write_text("changed")
        other = Path("catalog/z/second")
        other.mkdir(parents=True)
        (other / "spec.json").write_text("new")
        with patch.object(cli, "check", side_effect=[ValueError("error"), {"findings": 1}]) as call, \
                patch.object(cli, "describe"):
            self.assertEqual(self.run_gate()[0], 2)
        self.assertEqual(call.call_count, 2)

    def test_report_explains_scope(self):
        fixture = {"target": "linux-aarch64", "basis": "examples", "proof": "PROVED",
                   "constant_alternatives": [], "findings": 0, "cases": [{"status": "NO_WITNESS"}]}
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            cli.describe(fixture)
            fixture["cases"].append({"status": "ALTERNATIVE_ACCEPTED", "inputs": {},
                                     "expected": 5, "accepted": [5, -1], "name": "double_ext"})
            fixture["findings"] = 1
            cli.describe(fixture)
        self.assertIn("may still be incomplete", output.getvalue())
        self.assertIn("1 of 2 examples also accepts a wrong answer", output.getvalue())

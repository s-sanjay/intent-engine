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
        self.assertIn("The spec allows a wrong answer in 1 of 2 examples.", output.getvalue())

    def test_short_report_shows_where_the_constant_is_wrong(self):
        cases = [
            {"status": "ALTERNATIVE_ACCEPTED", "name": "dotfile", "expected": -1,
             "accepted": [-1, 3], "inputs": {"path_hex": b"/a/.env".hex(), "len": 7}},
            {"status": "ALTERNATIVE_ACCEPTED", "name": "double_ext", "expected": 5,
             "accepted": [5, -1], "inputs": {"path_hex": b"a.tar.gz".hex(), "len": 8}},
        ]
        report = {"target": "linux-x86_64", "findings": 2, "cases": cases,
                  "constant_alternatives": [-1]}
        with contextlib.redirect_stdout(io.StringIO()) as short:
            cli.describe(report)
        self.assertIn('path="a.tar.gz"  expected 5, spec also accepts -1', short.getvalue())
        self.assertIn("It accepts -1 for all 2 inputs.", short.getvalue())
        self.assertNotIn("/a/.env", short.getvalue())
        self.assertIn("--all", short.getvalue())
        with contextlib.redirect_stdout(io.StringIO()) as full:
            cli.describe(report, show_all=True)
        self.assertIn('path="/a/.env"  expected -1, spec also accepts 3', full.getvalue())
        self.assertIn("a.tar.gz", full.getvalue())
        self.assertNotIn("--all", full.getvalue())

    def test_mixed_findings_keep_rejected_examples_visible(self):
        report = {"target": "linux-x86_64", "findings": 2, "constant_alternatives": [],
                  "cases": [{"status": "ALTERNATIVE_ACCEPTED", "inputs": {"n": 7},
                             "expected": 0, "accepted": [0, 1]},
                            {"status": "EXAMPLE_REJECTED", "inputs": {"n": 9},
                             "expected": 0, "accepted": [2]}]}
        with contextlib.redirect_stdout(io.StringIO()) as output:
            cli.describe(report)
        self.assertIn("n=7  expected 0, spec also accepts 1", output.getvalue())
        self.assertIn("n=9  spec rejects the expected answer 0, accepts 2", output.getvalue())

    def test_buffer_display_escapes_controls_and_preserves_lengths(self):
        self.assertEqual(cli.input_label({"inputs": {"buf_hex": "410a", "len": 2}}),
                         'buf="A\\n"')
        self.assertEqual(cli.input_label({"inputs": {"buf_hex": "ff", "len": 0}}),
                         "buf=b'\\xff', len=0")

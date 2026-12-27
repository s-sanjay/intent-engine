"""Adapter and error handling only. See replay.py for unmodified upstream inputs."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import zero_intent as cli


class ReviewTests(unittest.TestCase):
    def test_wide_values_stay_exact(self):
        self.assertEqual(cli.bits(-1, 64), "0xffffffffffffffff")
        self.assertEqual(cli.bits(2**64 - 2, 64), "0xfffffffffffffffe")
        self.assertEqual(cli.bits(2**32 - 1, 32), 4294967295)

    def test_no_duplicate_expected_value(self):
        self.assertEqual(cli.alternatives({"path_hex": "6162"}, -1, -1, 99, 32), [0, 1, 2])
        self.assertEqual(cli.alternatives({}, 1, 0, 1, 32), [0])

    def test_empty_suite_refused(self):
        with self.assertRaisesRegex(ValueError, "no cases"):
            cli.build_examples({"cases": []}, {"returns": [{"name": "r", "sort": "u32"}]}, None, 1)

    def test_invalid_buffer_slices_refused(self):
        row = {"params": {"p": {"offset": 1, "len": 1, "buffer": "b"}}, "buffers": {"b": "41"}}
        abi = {"params": [{"kind": "ptr", "name": "p", "access": "read"}]}
        with self.assertRaisesRegex(ValueError, "whole buffer"):
            cli.example(row, True, {"memory": {"side_effect_class": "pure"}, "abi": abi})

    def test_preconditions_errors_and_incomplete_reports_never_count_as_success(self):
        cases = [("one", {}, [0, 1])]
        for code in ("requires-failed", "out-of-span-load", "iteration-limit", None):
            with self.subTest(code=code), tempfile.TemporaryDirectory() as d:
                outcomes = [{"name": "0.0", "code": "ok", "ok": True}]
                if code:
                    outcomes.append({"name": "0.1", "code": code, "ok": False})
                report = {"code": "spec-eval-failed", "cases": outcomes}
                with patch.object(cli, "invoke", return_value=report), self.assertRaises(ValueError):
                    cli.evaluate([], Path(d), cases, "r", 64, False)

    def test_expected_rejection_is_distinct_from_two_accepted_values(self):
        outcomes = [{"name": "0.0", "code": "ensures-failed", "ok": False},
                    {"name": "0.1", "code": "ok", "ok": True}]
        report = {"code": "spec-eval-failed", "cases": outcomes}
        with tempfile.TemporaryDirectory() as d, patch.object(cli, "invoke", return_value=report):
            result = cli.evaluate([], Path(d), [("one", {}, [1, 0])], "r", 32, False)
        self.assertEqual(result[0]["status"], "EXAMPLE_REJECTED")


if __name__ == "__main__":
    unittest.main()

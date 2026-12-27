import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from intent.core import MAX_CASES, Contract
from intent.review import approve, diff, inspect, review


def example(x, expected):
    return {"name": f"at-{x}", "input": {"x": x}, "expected": expected}


def fixture(**overrides):
    return {
        "schema": 1, "id": "sign", "title": "Classify by sign", "source": "Example",
        "intent": "Return one if positive, zero otherwise.", "scope": "Small integers",
        "domain": {"x": [0, 1, 2]},
        "rules": [
            {"id": "zero", "description": "Zero", "when": "x < 1", "expect": "0"},
            {"id": "positive", "description": "Positive", "when": "otherwise", "expect": "1"},
        ],
        "examples": [example(0, 0), example(1, 1), example(2, 1)],
        **overrides,
    }


class ContractTests(unittest.TestCase):
    def test_gap_and_overlap_have_witnesses(self):
        for guard, issue, x in [("x > 1", "gap", 1), ("x >= 0", "overlap", 0)]:
            with self.subTest(guard=guard):
                data = fixture()
                data["rules"][1]["when"] = guard
                report = Contract(data).assess()
                self.assertGreater(report["errors"], 0)
                self.assertIn(issue, report["issues"][0]["message"])
                self.assertEqual(report["issues"][0]["input"], {"x": x})

    def test_unreachable_and_ambiguous_types(self):
        for field, expr, issue in [
            ("when", "x < 0", "unreachable"),
            ("when", "x", "boolean"),
            ("expect", "False", "inconsistent output type"),
        ]:
            with self.subTest(expr=expr):
                data = fixture()
                data["rules"][0][field] = expr
                issues = Contract(data).assess()["issues"]
                self.assertTrue(any(issue in i["message"] for i in issues), issues)
        report = Contract(fixture(examples=[example(0, False)])).assess()
        self.assertFalse(report["examples"][0]["ok"])
        with self.assertRaisesRegex(ValueError, "outside"):
            Contract(fixture(examples=[example(False, 0)]))

    def test_domain_limits(self):
        maximum = {"min": 0, "max": MAX_CASES - 1}
        self.assertEqual(Contract(fixture(domain={"x": maximum})).size, MAX_CASES)
        with self.assertRaisesRegex(ValueError, "combinations exceed"):
            Contract(fixture(domain={"x": maximum, "y": [0, 1]}))
        for domain in ({"x": {"min": 0, "max": MAX_CASES}},
                       {"x": {"min": 2, "max": 1}}, {"x": []}, {"x": [0, False, 2]},
                       {"x": [0, 1, 2, 2]}, {"x": [0, 1, 2, 2**64]}):
            with self.subTest(domain=domain), self.assertRaises(ValueError):
                Contract(fixture(domain=domain))

    def test_missing_or_repeated_examples(self):
        first = example(0, 0)
        for examples in ([], [first, dict(example(1, 1), name=first["name"])],
                         [first, dict(first, name="another")]):
            with self.subTest(examples=examples), self.assertRaisesRegex(ValueError, "example"):
                Contract(fixture(examples=examples))
        self.assertIn("positive", Contract(fixture(examples=[first])).assess()["warnings"][0])

    def test_mutations_distinguish_survivors_from_equivalent_changes(self):
        sparse = [example(0, 0), example(2, 1)]
        contract = Contract(fixture(examples=sparse))
        edits = list(contract.challenge())
        survivor, = [m for m in edits if m["status"] == "survived"]
        self.assertEqual(survivor["input"], {"x": 1})
        self.assertEqual((survivor["original"], survivor["alternative"]), (1, 0))
        self.assertEqual(contract.decide({"x": 1}), ("positive", 1))
        smaller = Contract(fixture(domain={"x": [0, 2]}, examples=sparse))
        self.assertCountEqual([m["status"] for m in smaller.challenge()],
                              ["caught", "caught", "equivalent"])

    def test_diff_includes_both_domains_and_compares_types(self):
        left = Contract(fixture())
        change = fixture(domain={"x": [1, 2, 3]}, examples=[example(1, False), example(2, True)])
        change["rules"][0].update(when="x < 2", expect="False")
        change["rules"][1]["expect"] = "True"
        result = diff(left, Contract(change))
        self.assertFalse(result["ok"])
        self.assertEqual((result["removed"], result["added"], result["changed"]), (1, 1, 2))
        booleans = fixture(domain={"x": [False, True]}, examples=[example(False, 0)])
        booleans["rules"][0]["when"] = "not x"
        result = diff(left, Contract(booleans))
        self.assertEqual((result["removed"], result["added"], result["changed"]), (3, 2, 0))


class ReviewTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "sign.toml"

    def test_approval_requires_reviewer_and_exact_digest_then_expires_on_edit(self):
        c = Contract(fixture(), self.path)
        self.assertFalse(inspect(c, require_approval=True)["ok"])
        for reviewer, digest in [(" ", c.digest), ("Pat", c.digest[:8])]:
            with self.assertRaises(ValueError):
                approve(c, reviewer, digest)
        self.assertEqual(review(c)["status"], "pending")
        approve(c, "Pat", c.digest)
        self.assertTrue(inspect(c, require_approval=True)["ok"])
        changed = Contract(fixture(source="New reference"), self.path)
        self.assertTrue(diff(c, changed)["ok"])
        self.assertEqual(review(changed)["status"], "stale")
        self.assertFalse(inspect(changed)["ok"])
        approve(changed, "Sam", changed.digest)
        self.assertEqual(review(changed)["reviewer"], "Sam")

    def test_approval_blocked_by_questions_and_surviving_mutations(self):
        for data in (fixture(questions=["Should zero count?"]),
                     fixture(examples=[example(0, 0), example(2, 1)])):
            c = Contract(data, self.path)
            self.assertFalse(inspect(c, strict=True, mutations=True)["ok"])
            with self.assertRaises(ValueError):
                approve(c, "Pat", c.digest)
            self.assertEqual(review(c)["status"], "pending")

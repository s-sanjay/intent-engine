import json
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import unittest
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]


class CLI(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def run_cli(self, *args, status=0):
        p = subprocess.run([sys.executable, "-B", ROOT/"bin"/"intent", *args],
                           cwd=self.root, text=True, capture_output=True)
        self.assertEqual(p.returncode, status, p.stderr + p.stdout[:500])
        self.assertNotIn("Traceback", p.stderr)
        return p.stdout

    def test_bundled_demos_run_outside_checkout(self):
        examples = {
            "tantivy": ("8/12", "12/12", "nonbreaking space"),
            "sqlite": ("14/28", "28/28", "3 NOT IN (2, NULL)"),
            "lucene": ("180/198", "198/198", "reverse order"),
            "kafka": ("7/9", "9/9", "orders.eu"),
            "postgres": ("22/24", "24/24", "CHAR(4)"),
        }
        for suite, (first, fixed, detail) in examples.items():
            with self.subTest(suite=suite):
                output = self.run_cli("demo", suite)
                self.assertIn(detail, output)
                self.assertIn(first + " cases match", output)
                self.assertIn(fixed + " cases match", output)
                self.assertIn(suite, self.run_cli("demo", "--help"))
        self.assertEqual(self.run_cli("demo"), self.run_cli("demo", "tantivy"))
        self.run_cli("demo", "missing", status=2)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_inline_challenge_needs_only_examples(self):
        args = ("challenge", "--rule", "x >= 50", "--no", "49", "--yes", "51")
        out = self.run_cli(*args)
        self.assertIn("Your examples fit both x >= 50 and x > 50.", out)
        self.assertIn("Try x=50. The first gives true, the second false.", out)
        report = json.loads(self.run_cli(*args, "--strict", "--json", status=1))
        self.assertFalse(report["ok"])
        rule, = report["contracts"]
        self.assertEqual(rule["size"], 3)
        self.assertEqual(rule["domain"]["x"], {"min": 49, "max": 51})
        self.assertEqual(rule["review"]["status"], "pending")
        fixed = self.run_cli(*args, "50", "--strict")
        self.assertIn("No missed changes", fixed)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_inline_challenge_preserves_the_supplied_answers(self):
        self.assertIn("Try x=0", self.run_cli(
            "challenge", "--rule", "x >= 0", "--no", "-1", "--yes", "1"))
        bad = self.run_cli("challenge", "--rule", "x > 50", "--no", "49", "--yes", "50", status=1)
        self.assertIn("expected True, got False", bad)
        self.assertNotIn("fit both", bad)

    def test_inline_challenge_refuses_invalid_or_mixed_inputs(self):
        rule = ("--rule", "x >= 0")
        samples = ("--no", "-1", "--yes", "1")
        for args in (rule, samples, (*rule, "--yes", "1"), (*rule, "--yes", "1", "1"),
                     (*rule, "--no", "0", "--yes", "100000"), (*rule, *samples, "--require-approval"),
                     ("a.toml", *rule, *samples), ("--rule", "unknown >= 0", *samples),
                     ("--rule", "print(x)", *samples)):
            with self.subTest(args=args):
                self.run_cli("challenge", *args, status=2)

    def test_init_strict_approve_drift(self):
        self.run_cli("init", "demo.cap")
        path = self.root/"contracts/demo/cap/intent.toml"
        original = path.read_text()
        self.run_cli("init", "demo.cap", status=2)
        self.assertEqual(original, path.read_text())
        self.run_cli("check", "--strict", status=1)
        approved = "\n".join(line for line in original.splitlines() if not line.startswith("questions"))
        path.write_text(approved)
        digest = json.loads(self.run_cli("show", "demo", "--json"))["digest"]
        self.run_cli("approve", "demo", "--digest", digest, "--reviewer", "Reviewer")
        self.run_cli("check", "--require-approval", "--strict")
        path.write_text(approved.replace("Example requirement", "Changed requirement"))
        self.assertIn("stale", self.run_cli("check", status=1))

    def test_input_and_output_paths(self):
        name = "demo"
        self.run_cli("init", name)
        self.assertEqual(json.loads(self.run_cli("explain", name, "available=5", "--json"))["output"], 3)
        self.assertIn("outside", self.run_cli("explain", name, "available=7", "--json", status=2))
        self.assertIn("unknown contract", self.run_cli("show", "nomatch", "--json", status=2))
        rows = [json.loads(row) for row in self.run_cli("export", name).splitlines()]
        self.assertEqual(len(rows), 7)
        self.assertEqual(rows[4], {"input": {"available": 4}, "expected": 3, "rule": "R2"})
        self.assertEqual(json.loads(self.run_cli("export", name, "--format", "contract"))["id"], name)
        self.assertTrue(json.loads(self.run_cli("diff", name, name, "--json"))["ok"])

    def test_markdown_and_html_escaping(self):
        text = 'A "draft"\n</script><script>alert(1)</script>\nRésumé 🚀'
        (self.root/"idea.md").write_text(text)
        self.run_cli("init", "demo", "--from", "idea.md")
        report = json.loads(self.run_cli("challenge", "--json", "--html", "review.html"))
        self.assertEqual(report["contracts"][0]["intent"], text)
        html = (self.root/"review.html").read_text()
        self.assertNotIn("/*__DATA__*/", html)
        self.assertNotIn("</script><script>", html)
        self.assertEqual(html.count("</script>"), 1)

    def test_protocol_and_failure_exits(self):
        self.run_cli("init", "demo")
        prefix = ["compare", "demo", "--json", "--", sys.executable, "-c"]
        script = "import json,sys\nfor line in sys.stdin: print(json.dumps({'output': min(3,json.loads(line)['available'])}))"
        self.assertTrue(json.loads(self.run_cli(*prefix, script))["ok"])
        result = json.loads(self.run_cli(*prefix, script.replace("min(3", "min(4"), status=1))
        self.assertEqual(result["mismatches"], 3)
        self.assertEqual(result["examples"][0]["input"], {"available": 4})
        self.assertIn("missing response", self.run_cli(*prefix, "pass", status=2))

    def test_replay_preserves_embedded_nul_and_unicode_separators(self):
        # Include a literal backslash-u string to distinguish it from a NUL.
        inputs = ["a\0b", "x\u2028y", "x\u2029y", "z\n'", r"a\u0000b"]
        path = self.root / "strings.toml"
        path.write_text(f"""
schema = 1
id = "strings"
title = "Return the text"
intent = "Echo the input unchanged."
source = "Test fixture"
scope = "Five strings"
[domain]
text = {json.dumps(inputs)}
[[rules]]
id = "echo"
description = "Identity"
when = "otherwise"
expect = "text"
[[examples]]
name = "NUL"
input = {{text = "a\\u0000b"}}
expected = "a\\u0000b"
""", encoding="utf-8")
        script = 'import sys\nfor line in sys.stdin: print(\'{"output":""}\')'
        output = self.run_cli("compare", path, "--", sys.executable, "-c", script, status=1)
        self.assertNotIn("\0", output)
        commands = [shlex.split(s) for s in output.splitlines() if s.strip().startswith("intent explain")]
        self.assertEqual(len(commands), len(inputs))
        for command, value in zip(commands, inputs):
            result = json.loads(self.run_cli(*command[1:], "--json"))
            self.assertEqual(result["input"], {"text": value})
            self.assertEqual(result["output"], value)
        self.assertEqual(len(self.run_cli("export", path).splitlines()), len(inputs))

        path.write_text(path.read_text(encoding="utf-8").replace('expected = "a', 'expected = "z'),
                        encoding="utf-8")
        for action in ("check", "show", "challenge"):
            with self.subTest(action=action):
                output = self.run_cli(action, path, status=1)
                line = next(s for s in output.splitlines() if s.strip().startswith("intent explain"))
                command = shlex.split(line)
                self.assertEqual(command[2], str(path))
                self.assertEqual(json.loads(self.run_cli(*command[1:], "--json"))["output"], inputs[0])

    def test_explain_json_input_checks_the_domain(self):
        self.run_cli("init", "demo")
        for value in ['{"available":2,"available":4}', '{"available":false}', '{"available":7}',
                      '[]', '{}', '{"other":1}', '{']:
            with self.subTest(value=value):
                self.run_cli("explain", "demo", "--input-json", value, status=2)
        self.run_cli("explain", "demo", "available=1", "--input-json", '{"available":2}', status=2)
        self.run_cli("explain", "demo", status=2)

    def test_compare_replays_resolve_the_same_file(self):
        self.run_cli("init", "demo.cap")
        folder = Path("Sam's examples")
        (self.root / folder).mkdir()
        external = folder / "intent.toml"
        shutil.copyfile(self.root / "contracts/demo/cap/intent.toml", self.root / external)
        script = 'import sys\nfor line in sys.stdin: print(\'{"output":0}\')'
        for target, expected in [("demo.cap", "demo.cap"), ("demo", "demo.cap"),
                                 (folder, external), (external, external)]:
            with self.subTest(target=target):
                out = self.run_cli("compare", target, "--", sys.executable, "-c", script, status=1)
                command = shlex.split(out.splitlines()[2])
                self.assertEqual(command, ["intent", "explain", str(expected), "available=1"])
                self.assertEqual(json.loads(self.run_cli(*command[1:], "--json"))["output"], 1)

    @unittest.skipUnless(shutil.which("node"), "shipping rewrite requires Node.js")
    def test_shipping_rewrite(self):
        example = ROOT / "examples/shipping"
        prefix = ["compare", example / "intent.toml", "--json", "--"]
        rewrite = ["node", example / "rewrite.mjs"]
        for adapter in ([sys.executable, example / "original.py"], rewrite):
            result = json.loads(self.run_cli(*prefix, *adapter))
            self.assertEqual((result["inputs"], result["mismatches"]), (101, 0))
        broken = json.loads(self.run_cli(*prefix, *rewrite, "--broken", status=1))
        self.assertEqual(broken["mismatches"], 1)
        self.assertEqual(broken["examples"], [
            {"input": {"subtotal": 50}, "expected": True, "actual": False, "rule": "S1"}
        ])

    def test_real_contracts(self):
        result = json.loads(self.run_cli("challenge", ROOT/"contracts", "--json", "--strict"))
        reports = result["contracts"]
        self.assertGreaterEqual({r["id"].partition(".")[0] for r in reports},
                         {"sqlite", "kafka", "postgres", "lucene", "tantivy"})
        self.assertGreaterEqual(len(reports), 50)
        self.assertEqual(len({r["id"] for r in reports}), len(reports))
        self.assertTrue(all(sum(a["inputs"] for a in r["rules"])==r["size"] for r in reports))

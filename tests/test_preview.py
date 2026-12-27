import json
import subprocess
import sys
import unittest
from pathlib import Path

from scripts.guide import read_guide
from intent.demo import DEMOS, contract_for
from intent.adapter import AdapterError, run_adapter, run_batch
from intent.core import Contract
from intent.review import compare_adapter, compare_values

ROOT = Path(__file__).resolve().parents[1]


class PreviewTests(unittest.TestCase):
    def test_guide_covers_all_published_examples(self):
        guide = read_guide(ROOT / "docs/examples.md")
        results = json.loads((ROOT / "docs/results.json").read_text(encoding="utf-8"))
        linked = {Contract.load(ROOT / path).id for path in guide}
        self.assertTrue({c["id"] for c in results["contracts"]} <= linked)
        self.assertTrue(all("→" in value["example"] for value in guide.values()))

    def test_bundled_contracts_match_packaging_and_checkout(self):
        import tomllib
        project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
        samples = project["tool"]["setuptools"]["package-data"]["intent.samples"]
        self.assertCountEqual(samples, [d.path + "/intent.toml" for d in DEMOS.values()])
        for demo in DEMOS.values():
            c = Contract.load(ROOT / "contracts" / demo.path / "intent.toml")
            self.assertEqual(c.digest, contract_for(demo).digest)

    def test_compatible_port_and_naive_differences(self):
        c = Contract.load(ROOT / "contracts/tantivy/whitespace/intent.toml")
        port = [sys.executable, str(ROOT / "examples/whitespace.py")]
        self.assertTrue(compare_adapter(c, port)["ok"])
        diff = compare_adapter(c, [*port, "--naive"])
        self.assertEqual({e["input"]["separator"] for e in diff["examples"]},
                         {11, 160, 8195, 12288})
        self.assertEqual(diff["mismatches"], 4)

    def test_demo_batch_is_separate_from_public_flat_protocol(self):
        batch = [{"slug": "one", "input": {"value": 3}},
                 {"slug": "two", "input": {"value": -1}}]
        cmd = [sys.executable, "-c", "import sys,json\nfor s in sys.stdin: "
               "print(json.dumps({'output':json.loads(s)['input']['value']}))"]
        self.assertEqual(run_batch(cmd, batch), [3, -1])
        with self.assertRaises(AdapterError):
            run_adapter(cmd, batch)
        with self.assertRaises(AdapterError):
            run_batch(cmd, [{"input": {}}])

    def test_batch_fails_on_truncated_values(self):
        c = Contract.load(ROOT / "contracts/kafka/topic-collision/intent.toml")
        with self.assertRaisesRegex(ValueError, "responses"):
            compare_values(c, [True])

    def test_root_shortcut_and_scoped_list(self):
        def command(*args):
            return json.loads(subprocess.check_output(
                [sys.executable, "-m", "intent", *args, "--json"], cwd=ROOT))
        self.assertEqual(command("explain", "sqlite", "hi=0", "lo=1")["output"], 65536)
        self.assertGreaterEqual(len(command("list", "sqlite")), 13)

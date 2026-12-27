import json
import subprocess
import sys
import unittest
from pathlib import Path

from intent.adapter import AdapterError, run_adapter, run_batch
from intent.core import Contract
from intent.review import compare_adapter, compare_values

ROOT = Path(__file__).resolve().parents[1]


class PreviewTests(unittest.TestCase):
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

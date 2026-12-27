"""Refresh the browser replay with measurements from all three implementations."""
from pathlib import Path
import json
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from intent.adapter import run_adapter
from intent.core import Contract

contract = Contract.load(ROOT / "contracts/tantivy/whitespace/intent.toml")
rows = list(contract.inputs())
reference = [sys.executable, str(ROOT / "adapters/upstream/more_tantivy.py"), "whitespace"]
port = [sys.executable, str(ROOT / "examples/whitespace.py")]
counts = [run_adapter(cmd, rows) for cmd in [reference, port + ["--naive"], port]]
if counts[0] != counts[2] or counts[0] != [contract.decide(r)[1] for r in rows]:
    raise SystemExit("reference, corrected port and contract must agree")
replay = {r["separator"]: list(triple) for r, triple in zip(rows, zip(*counts))}
site = ROOT / "docs/index.html"
before = site.read_text(encoding="utf-8")
replacement = "const replay=" + json.dumps(replay, separators=(",", ":")) + ";"
after, count = re.subn(r"^const replay=.*;$", replacement, before, flags=re.M)
if count != 1:
    raise SystemExit("expected exactly one replay line")

# Keep the checkout example tied to the actual ports and the policy contract.
example = ROOT / "examples" / "shipping"
policy = Contract.load(example / "intent.toml")
orders = list(policy.inputs())
if [row["subtotal"] for row in orders] != list(range(101)):
    raise SystemExit("checkout replay expects whole-dollar subtotals 0 to 100")
js = ["node", str(example / "rewrite.mjs")]
shipping = {
    "policy": [policy.decide(row)[1] for row in orders],
    "original": run_adapter([sys.executable, str(example / "original.py")], orders),
    "broken": run_adapter(js + ["--broken"], orders),
    "fixed": run_adapter(js, orders),
}
if not shipping["policy"] == shipping["original"] == shipping["fixed"]:
    raise SystemExit("original, fixed port and shipping policy must agree")
if [i for i, value in enumerate(shipping["broken"]) if value != shipping["policy"][i]] != [50]:
    raise SystemExit("the incorrect port should differ only at $50")
bits = {name: [int(v) for v in values] for name, values in shipping.items()}
replacement = "const shipping=" + json.dumps(bits, separators=(",", ":")) + ";"
updated, count = re.subn(r"^const shipping=.*;$", replacement, after, flags=re.M)
if count != 1:
    raise SystemExit("expected exactly one checkout replay line")
site.write_text(updated, encoding="utf-8")

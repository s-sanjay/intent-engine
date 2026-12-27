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
site.write_text(after, encoding="utf-8")

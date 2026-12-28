"""Replay fixed public data only. Never import a checked project's build scripts."""
import json
import os
from pathlib import Path
import subprocess
import time
from http.client import IncompleteRead
from urllib.error import HTTPError, URLError
from urllib.request import urlopen

ZERO = "vercel-labs/zerolang/7972e54f2991707bd0208eb3491b60b7089c4100"
ZILCH = "richardanaya/zilchjs/8e3ab4fde7c786c30a4628e2ce6f727b388526e5"
ROOT = Path("evidence")


def fetch(repo, path, dest):
    dest.parent.mkdir(parents=True, exist_ok=True)
    url = f"https://raw.githubusercontent.com/{repo}/{path}"
    for attempt in range(5):
        try:
            with urlopen(url, timeout=30) as response:
                content = response.read()
            break
        except (URLError, TimeoutError, IncompleteRead, ConnectionError) as exc:
            if isinstance(exc, HTTPError) and exc.code not in (408, 429, 500, 502, 503, 504):
                raise
            if attempt == 4:
                raise
            print(f"Retrying {path} after {exc}", flush=True)
            time.sleep(2 ** attempt)
    dest.write_bytes(content)


def catalog(name, category='path'):
    directory = ROOT / name
    for p in ("tests/public.json", "spec.json", "contract.json", "intent.md",
              f"src/x86_64/{name}.hex", "proof/x86_64/proof.json"):
        fetch(ZERO, f"catalog/{category}/{name}@0.0.0/{p}", directory / p)
    return directory


def leaf(name):
    # Mirror pack_single_leaf in scripts/verify-leaves.py. These sections
    # and all their lengths fit single-byte unsigned LEB128.
    directory = ROOT / name
    fetch(ZILCH, f"specs/{name}.spec.json", directory / "spec.json")
    source = directory / "body.hex"
    fetch(ZILCH, f"src/wasm32/{name}.hex", source)
    body = bytes.fromhex("".join(s.split("#")[0] for s in source.read_text().splitlines()))

    def sized(data):
        if len(data) >= 128:
            raise ValueError("unexpected section length")
        return bytes([len(data)]) + data

    sections = {
        1: bytes.fromhex("0160017f017f"),  # (i32) -> i32
        3: bytes.fromhex("0100"),
        5: bytes.fromhex("01010101"),
        7: b"\x02\x06memory\x02\x00" + sized(name.encode()) + bytes(2),
        10: b"\x01" + sized(body),
    }
    module = bytes.fromhex("0061736d01000000")
    for kind, data in sections.items():
        module += bytes([kind]) + sized(data)
    if name == "leaf_pages_for_bytes":
        if body.hex() != "00200041ffff036a4110760b":
            raise RuntimeError("unexpected body for runtime cross-check")
        (directory / "module.wasm").write_bytes(module)
    (directory / "module.hex").write_text(module.hex())
    return directory


REALITY = "kvnloo/reality-lab/e51194e9137f10033b1d0b75af396cb59188a515"


def review(d, *args, expect, refused=False):
    out = d / "audit"
    cmd = [Path(__file__).with_name("zero-intent").resolve(), "check",
           *args, "--evidence", out]
    print("Checking", d, flush=True)
    proc = subprocess.run(cmd, timeout=260)
    receipt = json.loads((out / "receipt.json").read_text())
    print(d.name, receipt.get("verdict"), receipt.get("solver"),
          receipt.get("spec_sha256"), flush=True)
    if refused:
        if proc.returncode != 2 or receipt.get("verdict") != "REFUTED" or (out / "report.json").exists():
            raise RuntimeError("expected a refutation before intent review")
        return
    if proc.returncode != expect:
        raise RuntimeError(f"expected status {expect}, got {proc.returncode} for {d}")
    return json.loads((out / "report.json").read_text())


def cases(d, param, result, pairs):
    path = d / "cases.json"
    path.write_text(json.dumps({"cases": [
        {"name": str(x), "inputs": {param: x}, "expected": {result: y}}
        for x, y in pairs]}, indent=2))
    return path


def replay():
    ROOT.mkdir(exist_ok=False)
    (ROOT / "sources.json").write_text(json.dumps([ZERO, ZILCH, REALITY], indent=2))
    # Pin the observed results *after* discovery. Only this test harness knows them.
    for family, name, total, with_gaps, constant in [
        ("path", "ext_off", 10, 5, -1),
        ("path", "dirname_len", 10, 9, 0),
        ("path", "basename_off", 10, 6, 0),
        ("path", "has_dotdot", 11, 10, 0),
        ("str", "ascii_is_ident", 12, 0, None),
        ("str", "ascii_trim_left", 8, 0, None),
        ("str", "ascii_trim_right", 7, 0, None),
        ("time", "is_leap_year", 16, 0, None),
        ("time", "rfc3339_date_valid", 18, 0, None),
    ]:
        d = catalog(name, family)
        result = review(d, d, expect=int(with_gaps > 0))
        expected_constants = [constant] if with_gaps else []
        if (result["findings"] != with_gaps or len(result["cases"]) != total or
                result["constant_alternatives"] != expected_constants or
                any(r["expected"] not in r["accepted"] for r in result["cases"])):
            raise RuntimeError(f"catalog results changed for {name}")

    fetch(ZILCH, "manifest.json", ROOT / "manifest.json")
    entries = json.loads((ROOT / "manifest.json").read_text())["proved_leaves"]
    recorded = {r["name"]: r["spec_sha256"] for r in entries}

    for name in ("leaf_pages_for_bytes", "leaf_is_digit"):
        d = leaf(name)
        flags = ["--hex", d / "module.hex", "--spec", d / "spec.json",
                 "--target", "wasm32", "--func", name]
        if name == "leaf_pages_for_bytes":
            result = review(d, *flags, expect=1)
            subprocess.run(["node", Path(__file__).with_name("pages.mjs"), d], check=True)
        else:
            pairs = [(i, int(48 <= i <= 57)) for i in range(256)]
            result = review(d, *flags, "--cases", cases(d, "c", "r", pairs), expect=0)
        if result["spec_sha256"] != recorded[name]:
            raise RuntimeError(f"spec digest differs from ZilchJS manifest for {name}")

    # Same published arithmetic spec for both. Examples from test-coverage.mjs.
    for name in ("multiply", "three-shift"):
        d = ROOT / name
        for p in (name + ".hex", "260101.spec.json"):
            fetch(REALITY, "experiments/pixel-rounding/" + p, d / p)
        fixture = cases(d, "sum", "rounded", [(0, 0), (260100, 1020), (130943, 514)])
        review(d, "--hex", d / (name + ".hex"), "--spec", d / "260101.spec.json",
               "--target", "wasm32", "--func", "sample", "--cases", fixture,
               expect=0, refused=name == "three-shift")

    summary = ["## Zero Intent replay", "",
               "| Routine | Zero verdict | Review | Inputs needing review |",
               "|---|---|---|---:|"]
    for path in sorted(ROOT.glob("*/audit/receipt.json")):
        verdict = json.loads(path.read_text())["verdict"]
        report_file = path.with_name("report.json")
        basis, counts = "Skipped", "—"
        if report_file.exists():
            report = json.loads(report_file.read_text())
            basis = report["basis"]
            counts = f"{report['findings']} of {len(report['cases'])}"
        summary.append(f"| {path.parents[1].name} | {verdict} | {basis} | {counts} |")
    summary += ["", "Several inputs can expose the same gap. Zero means no gap was found "
                "among the answers tested. The spec may still be incomplete. The evidence "
                "artifact contains the original inputs, receipts and individual evaluations."]
    report_text = "\n".join(summary) + "\n"
    (ROOT / "summary.md").write_text(report_text)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as out:
            out.write(report_text)


if __name__ == "__main__":
    replay()

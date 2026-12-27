"""Replay fixed public data only. Never import a checked project's build scripts."""
import json
from pathlib import Path
import subprocess
from urllib.request import urlopen

ZERO = "vercel-labs/zerolang/7972e54f2991707bd0208eb3491b60b7089c4100"
ZILCH = "richardanaya/zilchjs/8e3ab4fde7c786c30a4628e2ce6f727b388526e5"
ROOT = Path("evidence")


def fetch(repo, path, dest):
    dest.parent.mkdir(parents=True, exist_ok=True)
    with urlopen(f"https://raw.githubusercontent.com/{repo}/{path}", timeout=30) as r:
        dest.write_bytes(r.read())


def catalog(name):
    directory = ROOT / name
    for p in ("tests/public.json", "spec.json", "contract.json", "intent.md",
              f"src/x86_64/{name}.hex", "proof/x86_64/proof.json"):
        fetch(ZERO, f"catalog/path/{name}@0.0.0/{p}", directory / p)
    return directory


def pages():
    # Mirror pack_single_leaf in scripts/verify-leaves.py. These sections
    # and all their lengths fit single-byte unsigned LEB128.
    name = "leaf_pages_for_bytes"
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
    (directory / "module.hex").write_text(module.hex())
    return directory


def prove(d, *args):
    cmd = ["zero", "--experimental=prove", "prove", "--no-cache", "--solver", "z3",
           "--spec", "spec.json", *args]
    p = subprocess.run(cmd, cwd=d, capture_output=True, text=True, timeout=90)
    (d / "proof.json").write_text(p.stdout)
    print(d, p.returncode, p.stdout[:400], p.stderr[:400], flush=True)
    result = json.loads(p.stdout)
    if p.returncode or not result.get("ok") or result.get("verdict") != "PROVED":
        raise RuntimeError(f"Proof failed for {d}")


if __name__ == "__main__":
    prove(pages(), "--target", "wasm32", "--func", "leaf_pages_for_bytes",
          "--hex", "module.hex")
    for routine in ("ext_off", "dirname_len", "basename_off", "is_abs"):
        prove(catalog(routine), "--target", "linux-x86_64", "--contract", "contract.json",
              "--hex", f"src/x86_64/{routine}.hex", "--hints", "proof/x86_64/proof.json")

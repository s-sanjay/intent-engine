"""JSONL bridge to the single reviewed x86-64 SQLite page-size decoder."""
import ctypes
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
# Pin the reviewed receipt, including its code, specification and hints hashes.
RECEIPT = "3758589e2e2c56c8d7eec1d29293fc0d58f2da226a421cbbf78acdd153662a2b"
WRAPPER = "e54005ad9cbb8a3272a9914b3fef576c4ed112367622b85c46a5f446562a1cf2"


def check(data, digest, label):
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"{label} checksum mismatch")


def build(folder):
    receipt = (HERE / "receipt.json").read_bytes()
    check(receipt, RECEIPT, "receipt")
    proof = json.loads(receipt)
    if not (proof["ok"] and proof["verdict"] == "PROVED" and proof["target"] == "linux-x86_64"):
        raise ValueError("expected a successful Linux x86-64 proof")
    code = bytearray()
    for line in (HERE / "page_size.hex").read_text().splitlines():
        offset, data = line.partition(";")[0].split(":")
        if int(offset, 16) != len(code):
            raise ValueError("inconsistent code offsets")
        code.extend(bytes.fromhex(data))
    check(code, proof["code_sha256"].removeprefix("sha256:"), "code")
    for name in ("spec", "hints"):
        check((HERE / f"{name}.json").read_bytes(),
              proof[f"{name}_sha256"].removeprefix("sha256:"), name)
    wrapper = (HERE / "routine.S").read_bytes()
    check(wrapper, WRAPPER, "wrapper")
    (folder / "routine.bin").write_bytes(code)
    subprocess.run(["gcc", "-nostdlib", "-shared", "-x", "assembler", "-", "-o", "routine.so"],
                   input=wrapper, cwd=folder, check=True)
    decode = ctypes.CDLL(str(folder / "routine.so")).page_size
    decode.argtypes = (ctypes.c_uint8, ctypes.c_uint8)
    decode.restype = ctypes.c_uint64
    return decode


def main():
    if (platform.system(), platform.machine()) != ("Linux", "x86_64"):
        raise SystemExit("This native adapter requires Linux x86-64.")
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        decode = build(Path(tmp))
        for line in sys.stdin.buffer:
            try:
                row = json.loads(line)
                if (type(row) is not dict or row.keys() != {"hi", "lo"}
                        or any(type(n) is not int or not 0 <= n <= 255 for n in row.values())):
                    raise ValueError("expected hi and lo as unsigned bytes")
                result = {"output": decode(row["hi"], row["lo"])}
            except (ValueError, RecursionError) as exc:
                result = {"error": str(exc)}
            print(json.dumps(result, separators=(",", ":")))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        raise SystemExit(str(exc)) from exc

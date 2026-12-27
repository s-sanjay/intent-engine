"""Run the pinned Java methods in one source-mode VM. Use --fetch once first."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import urllib.request

HERE = Path(__file__).resolve().parent
JARS = {
    "org/apache/lucene/lucene-core/9.10.0/lucene-core-9.10.0.jar":
        "afc1ad402b2584a7c1c7ce928d8bb46cbb800f5c66cee8aa86b7481ab17fb0b5",
    "org/apache/kafka/kafka-clients/3.9.0/kafka-clients-3.9.0.jar":
        "15c1e137f2c2c94398e27abc4060a03b6bde10bf9fac15e8f70c02320b202f18",
    "org/slf4j/slf4j-api/1.7.36/slf4j-api-1.7.36.jar":
        "d3ef575e3e4979678dc01bf1dcce51021493b4d11fb7f1be8ad982877c16a1c0",
}
KEYS = {"lucene": ("quarters", "length"), "kafka": ("key_hash", "partitions")}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", action="store_true")
    parser.add_argument("--jars", type=Path, default=Path(".intent/jars"))
    parser.add_argument("project", choices=KEYS, nargs="?")
    args = parser.parse_args()
    if not args.project and not args.fetch:
        parser.error("choose a project or use --fetch")
    paths = []
    for artifact, digest in JARS.items():
        path = args.jars / Path(artifact).name
        if args.fetch:
            with urllib.request.urlopen("https://repo.maven.apache.org/maven2/"+artifact, timeout=60) as f:
                data = f.read()
        elif path.is_file():
            data = path.read_bytes()
        else:
            raise SystemExit(f"Missing {path}. Run python3 adapters/upstream/upstream.py --fetch")
        if hashlib.sha256(data).hexdigest() != digest:
            raise SystemExit(f"Unexpected digest for {path}")
        if args.fetch:
            args.jars.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        paths.append(str(path))
    if not args.project:
        return
    pairs = []
    for line in sys.stdin:
        row = json.loads(line)
        a, b = (row[k] for k in KEYS[args.project])
        if type(a) is not int or type(b) is not int:
            raise SystemExit("Expected two integers")
        pairs.append(f"{a} {b}\n")
    raw = subprocess.check_output(["java", "-cp", os.pathsep.join(paths),
        str(HERE/"Reference.java"), args.project], input="".join(pairs), text=True)
    for value in raw.splitlines():
        print(json.dumps({"output": int(value)}))


if __name__ == "__main__":
    main()

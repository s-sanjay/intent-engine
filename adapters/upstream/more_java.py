"""Run one named contract or a mixed batch through pinned Kafka and Lucene APIs."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

from upstream import HERE, JARS


FIELDS = {
    "lucene.minimum-should": ("hits", "minimum"),
    "lucene.phrase-slop": ("gap", "slop", "reversed_order"),
    "lucene.point-range": ("lower", "upper"),
    "lucene.latitude": ("degrees",),
    "lucene.norm-length": ("length",),
    "lucene.packed-bytes": ("count", "bits"),
    "kafka.varint-size": ("value",),
    "kafka.producer-sequence": ("sequence", "increment"),
    "kafka.produce-format": ("version",),
    "kafka.retry-delay": ("initial", "attempt"),
    "kafka.quota": ("bound", "value", "upper"),
    "kafka.topic-collision": ("left", "right"),
}
SEARCH = {"lucene.minimum-should", "lucene.phrase-slop", "lucene.point-range"}


def classpath(directory):
    paths = []
    for artifact, digest in JARS.items():
        path = directory / Path(artifact).name
        if not path.is_file():
            raise SystemExit(f"Missing {path}. Run python3 adapters/upstream/upstream.py --fetch")
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise SystemExit(f"Unexpected digest for {path}")
        paths.append(str(path))
    return os.pathsep.join(paths)


def pack(slug, row):
    if slug not in FIELDS or not isinstance(row, dict) or row.keys() != set(FIELDS[slug]):
        raise ValueError(f"unexpected contract or fields for {slug}")
    args = [slug]
    for key in FIELDS[slug]:
        value = row[key]
        if key in ("left", "right"):
            if value not in (".", "_", "-"):
                raise ValueError("invalid topic separator")
        elif (slug, key) in {("kafka.quota", "upper"), ("lucene.phrase-slop", "reversed_order")}:
            if type(value) is not bool:
                raise ValueError(f"expected a boolean for {key}")
        elif type(value) is not int:
            raise ValueError(f"expected an integer for {key}")
        args.append(str(value).lower())
    return " ".join(args) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("slug", nargs="?", choices=FIELDS)
    parser.add_argument("--jars", type=Path, default=Path(".intent/jars"))
    args = parser.parse_args()
    request = []
    search = False
    for line in sys.stdin.buffer:
        data = json.loads(line)
        slug, row = (args.slug, data) if args.slug else (data["slug"], data["input"])
        request.append(pack(slug, row))
        search |= slug in SEARCH
    command = ["java", "-cp", classpath(args.jars), str(HERE / "MoreJava.java")]
    if search:
        command.append("index")
    output = subprocess.check_output(command, input="".join(request), text=True)
    results = output.splitlines()
    if len(results) != len(request):
        raise SystemExit("unexpected number of Java results")
    for result in results:
        print(json.dumps({"output": json.loads(result)}, separators=(",", ":")))


if __name__ == "__main__":
    main()

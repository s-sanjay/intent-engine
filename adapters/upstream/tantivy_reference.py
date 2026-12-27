"""Run the real filter with tantivy==0.22.2 (reports Rust Tantivy v0.22.0)."""

import json
import sys
from functools import lru_cache
from importlib.metadata import version

import tantivy


@lru_cache(maxsize=16)
def analyzer(limit):
    # RawTokenizer emits exactly one token, even for the empty string.
    return (tantivy.TextAnalyzerBuilder(tantivy.Tokenizer.raw())
            .filter(tantivy.Filter.remove_long(limit)).build())


def keep(byte_length, limit):
    if any(type(n) is not int or not 0 <= n <= 16 for n in (byte_length, limit)):
        raise ValueError
    # A representative UTF-8 token of exactly the requested byte length.
    pairs, tail = divmod(byte_length, 2)
    token = "é" * pairs + "a" * tail
    tokens = analyzer(limit).analyze(token)
    if tokens not in ([], [token]):
        raise RuntimeError("unexpected raw-token stream")
    return bool(tokens)


if __name__ == "__main__":
    if version("tantivy") != "0.22.2":
        sys.exit("This adapter requires the Python binding tantivy==0.22.2")
    for line in sys.stdin.buffer:
        try:
            result = {"output": keep(**json.loads(line))}
        except (ValueError, TypeError, RecursionError):
            result = {"error": "invalid Tantivy filter input"}
        print(json.dumps(result, separators=(",", ":")))

"""Standalone local examples. No contract files or upstream servers are used."""

import argparse
import json
import math
import sys


def tantivy(byte_length, limit):
    if min(byte_length, limit) < 0:
        raise ValueError
    # The limit is exclusive, even for an empty token.
    return byte_length in range(limit)


def lucene(quarters, length):
    if not (0 <= quarters <= 12 and 0 <= length <= 16):
        raise ValueError
    # Quarter steps are exact in binary floating point. Zero is an edit count.
    similarity = quarters / 4
    edits = (1 - similarity) * length if 0 < similarity < 1 else similarity
    return min(2, int(edits))


def kafka(key_hash, partitions):
    if not (-(2**31) <= key_hash < 2**31 and 0 < partitions < 2**31):
        raise ValueError
    # Reducing modulo 2**31 discards the sign bit of the supplied hash.
    return divmod(key_hash % (2**31), partitions)[1]


def postgres(dividend, divisor):
    if divisor == 0 or any(not -(2**31) <= n < 2**31 for n in (dividend, divisor)):
        raise ValueError
    # All int4 inputs are exactly representable. fmod keeps the dividend's sign.
    return int(math.fmod(dividend, divisor))


OPERATIONS = {"tantivy": tantivy, "lucene": lucene, "kafka": kafka, "postgres": postgres}


def unique_fields(pairs):
    row = dict(pairs)
    if len(row) != len(pairs):
        raise ValueError
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=OPERATIONS)
    operation = OPERATIONS[parser.parse_args().operation]
    for line in sys.stdin.buffer:
        try:
            row = json.loads(line.decode("utf-8"), object_pairs_hook=unique_fields)
            if not isinstance(row, dict) or any(type(v) is not int for v in row.values()):
                raise ValueError
            result = {"output": operation(**row)}
        except (TypeError, ValueError, RecursionError):
            result = {"error": "invalid input for " + operation.__name__}
        print(json.dumps(result, separators=(",", ":")))


if __name__ == "__main__":
    main()

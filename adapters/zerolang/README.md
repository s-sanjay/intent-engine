# SQLite page size in Zerolang

This adapter runs one reviewed 44-byte routine on Linux x86-64. From the project root, use Python 3.11+ and GCC on a writable filesystem that permits executable mappings.

```sh
printf '%s\n' '{"hi":0,"lo":1}' '{"hi":2,"lo":0}' | python3 -B adapters/zerolang/run.py
```

The output lines are `{"output":65536}` and `{"output":512}`. The adapter accepts two bytes per JSON line. The routine returns zero for an invalid encoding. A malformed input row produces an error object instead.

The adapter pins the SHA-256 digests of the receipt and assembly wrapper. It checks the code bytes, specification and register hints against the receipt, then uses GCC to link those bytes into a temporary shared library. It executes trusted native code in process. Review the source before running it. The checks detect accidental changes and depend on trusting this copy of the adapter.

## Repeat the proof

With [Zerolang](https://zerolang.ai/docs/install) and Z3 on PATH, run from this directory.

```sh
zero --experimental=prove prove --hex page_size.hex --spec spec.json --hints hints.json --solver z3
```

The [recorded result](receipt.json) is `PROVED` under Zerolang's x86-64 model. Reproduced with Zero 0.18.2 and Z3 5.5.0. This proof concerns the routine and [formal spec](spec.json) only. The engine separately compares actual output against the [TOML contract](../../contracts/sqlite/intent.toml) for all 65,536 byte pairs. Neither check verifies the host, the rest of a database header or the human interpretation of the requirement.

## Can a wrong decoder pass a proof?

Yes. A proof establishes what the code does relative to one specification. The [SQLite file format](https://sqlite.org/fileformat.html#page_size) gives us an independent way to check the specification.

Run this from the repository root with Zero and Z3 on PATH and Python 3.11+ with `sqlite3.Connection.serialize`.

```sh
python3 adapters/zerolang/check_intent.py
```

The [experiment](check_intent.py) creates eight in-memory databases, one for each supported page size. It reads bytes 16 and 17 from each serialized header and checks the size SQLite reports. It also runs three proofs from scratch. The two deliberate changes live in a temporary directory. The experiment never executes the modified machine code.

| Decoder result for `00 01` | Spec requires | Zero + Z3 | Spec vs SQLite headers |
|---:|---:|---|---:|
| 65,536 | 65,536 | PROVED | 8/8 |
| 1 | 65,536 | REFUTED | 8/8 |
| 1 | 1 | PROVED | 7/8 |

The last proof is valid. The last specification is wrong. A single header written by SQLite tells us why. These eight observations cover valid page sizes. Returning zero for the other byte pairs is our own API decision.

The proof covers one 44-byte routine with two byte inputs. A whole database also involves loops, floating-point operations, system calls and persistent state. Each requires explicit assumptions and verifier support. Nothing here proves the JavaScript port or SQLite as a whole.

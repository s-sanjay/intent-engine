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

# Reproduce the reference comparisons

The [captured JSON](results.json) and [offline report](report.html) cover 50 operations in five projects. The full run checked 71,007 contract inputs and 264 independent named examples. The 57 adapter runs produced 202,769 matching outputs. These totals include repeated comparisons against different implementations. Mutation testing caught 336 changes and classified 30 as equivalent within the selected domains. No change with a different observable outcome escaped the named examples.

| Project | Reference path | Scope |
|---|---|---|
| SQLite | SQLite 3.53.1 linked to Python | Twelve SQL probes plus eight database page sizes written by SQLite. The remaining 65,528 page fields use our local zero sentinel. No malformed files were opened. |
| Tantivy | Python binding 0.22.2, Rust library 0.22.0 | Real analyzers, including simple and whitespace tokenization, Unicode character windows, stop words and length filters. Token length uses one representative token per byte length. |
| Lucene | Java lucene-core 9.10.0 | Fuzzy-query settings, encoding functions and actual queries over a small in-memory index. |
| Kafka | Java kafka-clients 3.9.0 | Helpers for quotas, version mapping, retries, metrics, encoding, sequence wrap and partition selection. The keyed-partition example uses Utils.toPositive plus Java remainder on supplied hashes. No broker is required. |
| PostgreSQL | PostgreSQL 17.5 via PGlite 0.3.14 | Thirteen SQL expressions in WebAssembly. Sources are from PostgreSQL 17. No multi-session workloads. |

The core CLI needs no third-party packages. The default demo exercises 18 contracts with real adapters, including local rewrites, and runs contract checks for the rest. The full run adds all optional dependencies. A named contract can have several adapters.

On SQLite, a Node.js rewrite and the original Zerolang machine code both matched every byte pair. An intentionally incorrect second Node.js run failed exactly once, at 00 01. The [formal proof receipt](../adapters/zerolang/receipt.json) concerns the decoder's own formal spec. The TOML contract was checked separately by enumeration.

## Optional dependencies

The standard demo only needs Python with SQLite serialization. For the full run use a trusted checkout, Python 3.12 with venv and pip, a Java 21 JDK with source-file mode, Node.js 22+ with npm and GCC on Linux x86-64. Network access is only needed to set up the optional upstream dependencies.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install tantivy==0.22.2
.venv/bin/python adapters/upstream/upstream.py --fetch
mkdir -p .intent/pg
npm install --prefix .intent/pg --ignore-scripts --no-audit --no-fund --save-exact @electric-sql/pglite@0.3.14
.venv/bin/python demo.py --extended --upstream
```

The Java fetcher downloads three pinned Maven Central artifacts and checks their SHA-256 digests. The demo writes `.intent/results.json` and `.intent/report.html`. The version labels are for the pinned setup above. `--upstream` adds the four external references. `--extended` adds the JavaScript rewrite, its negative control and the native x86-64 decoder. Each switch can also run alone.

To narrow a debugging session to one upstream operation, use one of these commands after setup.

```sh
python3 -m intent compare sqlite.page-size -- python3 adapters/sqlite_reference.py
python3 -m intent compare tantivy.token-length -- .venv/bin/python adapters/upstream/tantivy_reference.py
python3 -m intent compare lucene.fuzzy-edits -- python3 adapters/upstream/upstream.py lucene
python3 -m intent compare kafka.key-partition -- python3 adapters/upstream/upstream.py kafka
cp adapters/upstream/postgres.mjs .intent/pg/
python3 -m intent compare postgres.int4-remainder --timeout 60 -- node .intent/pg/postgres.mjs
```


For the additional contracts use the adapter for that family. The Java runner takes the full ID. The other runners take the part after the project name.

```sh
python3 -m intent compare sqlite.not-in -- python3 adapters/more_sqlite.py not-in
python3 -m intent compare tantivy.whitespace -- .venv/bin/python adapters/upstream/more_tantivy.py whitespace
python3 -m intent compare lucene.phrase-slop --timeout 60 -- python3 adapters/upstream/more_java.py lucene.phrase-slop
python3 -m intent compare kafka.retry-delay --timeout 60 -- python3 adapters/upstream/more_java.py kafka.retry-delay
cp adapters/upstream/more_postgres.mjs .intent/pg/
python3 -m intent compare postgres.width-bucket --timeout 60 -- node .intent/pg/more_postgres.mjs width-bucket
```

## Dependency provenance

The preview contains original adapters and bounded behavior descriptions. Upstream projects supply their own packages and license terms. See [SQLite](https://sqlite.org/copyright.html), [Tantivy](https://github.com/quickwit-oss/tantivy), [Lucene](https://lucene.apache.org/), [Kafka](https://kafka.apache.org/), [SLF4J](https://www.slf4j.org/license.html), [PGlite](https://github.com/electric-sql/pglite) and [PostgreSQL](https://www.postgresql.org/about/licence/). The optional [Zerolang](https://github.com/vercel-labs/zerolang) and [Z3](https://github.com/Z3Prover/z3) tools are only needed to rerun the formal proof.

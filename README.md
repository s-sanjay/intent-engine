# Intent

**Find the inputs where a rewrite changes behavior.** Write a small contract in TOML, challenge it with mutations, then compare the original implementation and the rewrite using the same inputs.

Python 3.11+ · No runtime dependencies for the CLI · Apache-2.0 · Developer preview

[Quick start](#quick-start) · [First contribution](CONTRIBUTING.md) · [Contract format](docs/contracts.md) · [Reference runs](docs/upstream.md) · [Rewrite guide](docs/rewrites.md) · [Give feedback](https://github.com/s-sanjay/intent-engine/issues/new?template=feedback.yml)

## Quick start

**[Download the developer preview](https://github.com/s-sanjay/intent-engine/releases/tag/v0.2.0).** Open `intent-demo-0.2.0.html` in your browser to replay the tokenizer comparison and search the report offline.

To run the examples, extract the source archive or clone the repository. The offline demo is also available in the source folder at [docs/index.html](docs/index.html).

```sh
git clone https://github.com/s-sanjay/intent-engine.git
cd intent-engine
```

Run these commands from the project root with Python 3.11 or later. No installation needed.

```sh
python3 -m intent explain tantivy.whitespace separator=160
python3 -m intent compare tantivy.whitespace -- python3 examples/whitespace.py --naive
```

The second command deliberately exits with code 1. Python's default split and Tantivy's whitespace tokenizer disagree on four of twelve separators.

```text
FAIL  tantivy.whitespace   8/12 outputs matched
  R2   {"separator":11}   expected 1, got 2
  R2   {"separator":160}   expected 1, got 2
  R2   {"separator":8195}   expected 1, got 2
  R2   {"separator":12288}   expected 1, got 2
```

A nonbreaking space (U+00A0) splits two words in Python. Tantivy keeps them together. The [compatible port](examples/whitespace.py) follows the [five characters in the reference predicate](https://github.com/quickwit-oss/tantivy/blob/0.22.0/src/tokenizer/whitespace_tokenizer.rs#L33).

```sh
python3 -m intent compare tantivy.whitespace -- python3 examples/whitespace.py
python3 -m intent challenge --strict --html review.html
```

The first command now reports **12/12 matched**. Open `review.html` to explore all the contracts and their examples. [Read the case study](docs/findings.md) or try `python3 demo.py` for live comparisons using SQLite and sample rewrites.

## A contract you can read

The [Kafka topic example](contracts/kafka/topic-collision/intent.toml) covers names like `orders.eu`, `orders_eu` and `orders-eu`. Kafka's metrics helper treats periods and underscores alike. The interesting part of the contract fits in a few lines.

```toml
[domain]
left = [".", "_", "-"]
right = [".", "_", "-"]

[[rules]]
id = "R1"
description = "The names coincide exactly when both use a hyphen or neither does."
when = "True"
expect = "(left == '-') == (right == '-')"

[[examples]]
name = "Period and underscore merge"
input = { left = ".", right = "_" }
expected = true
```

## Try it on your own project

Run `python3 -m pip install .` inside a virtual environment. Alternatively, build a portable single-file CLI using `python3 tools.py` and run `python3 dist/intent.pyz`. The CLI discovers files named `intent.toml` underneath the current project's `contracts/` directory.

```sh
intent init search.limit
intent explain search.limit available=5
intent challenge search.limit
```

The starter caps the result at three. Save this sample as `limit.py`.

```python
import json, sys
for line in sys.stdin:
    print(json.dumps({"output": min(json.loads(line)["available"], 3)}))
```

```sh
intent compare search.limit -- python3 limit.py
```

Any trusted program that reads JSON Lines and returns one scalar per request can participate. Replace the sample rules and resolve the draft question before requesting review. Use `intent init NAME --from intent.md` to bring in existing prose. You or a coding agent write the executable rules and independent examples.

## What's in the preview?

| Suite | Contracts | Inputs | Example to explore |
|---|---:|---:|---|
| [SQLite](contracts/sqlite) | 13 | 67,966 | What happens to NOT IN when the list contains NULL? |
| [Tantivy](contracts/tantivy) | 10 | 415 | Does ASCII folding happen before or after length filtering? |
| [Lucene](contracts/lucene) | 7 | 1,283 | How much slop does a reversed phrase need? |
| [Kafka](contracts/kafka) | 7 | 654 | When do producer sequence numbers wrap? |
| [PostgreSQL](contracts/postgres) | 13 | 689 | How do fixed-width and text comparisons handle trailing spaces? |

The [release run](docs/results.json) checked 50 contracts and 71,007 input combinations. Each has a reference comparison, with scope and versions in [the reproduction guide](docs/upstream.md). The [offline report](docs/report.html) can be downloaded and opened locally. All contracts are pending human review.

Checks are exhaustive within each declared domain. Scope matters. A test of one Kafka helper says nothing about broker correctness. The [separate formal proof](adapters/zerolang/README.md) covers only the SQLite page-size machine routine. The engine currently models deterministic scalar results. Streams, distributed histories and crash recovery require additional analysis.

## Help shape Intent

Try a contract on an implementation you know. [Tell us which command confused you](https://github.com/s-sanjay/intent-engine/issues/new?template=feedback.yml) or [share a boundary case](https://github.com/s-sanjay/intent-engine/issues/new?template=behavior.yml). The [contributor guide](CONTRIBUTING.md) lists beginner tasks, review expectations and how to add an adapter.

Run `python3 -m unittest discover` and `python3 -m intent challenge --strict` before submitting. [Taplo](taplo.toml) points compatible editors to the [local schema](intent.schema.json). Coding agents can start with [AGENTS.md](AGENTS.md).

Licensed under [Apache-2.0](LICENSE). Optional dependencies are distributed separately. See [NOTICE](NOTICE) and [SECURITY.md](SECURITY.md).

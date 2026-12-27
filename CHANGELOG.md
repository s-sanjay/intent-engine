# Intent Engine releases

## 0.3.0 · Guided examples

- Run `intent demo` from any directory. See where a Python rewrite diverges, why the result matters and how to fix it. Five bundled demos work without a local project or external services.
- Try or install the CLI with [uv](README.md#install-with-uv). The wheel and zipapp both include the five demo contracts.
- Pick a question in the offline demo to open the corresponding rule. The [examples guide](docs/examples.md) and searchable report explain an input and its practical impact for each of the 50 checks.
- The reference comparisons were rerun. All 57 adapter runs gave the same results as 0.2.0.

## 0.2.0 · Developer preview

Try the [whitespace example](docs/findings.md) first. A Python rewrite of a tokenizer changed four of twelve results. Compare both versions and inspect the nonbreaking space that exposed the difference.

- Expanded the original five contracts to 50 across SQLite, Tantivy, Lucene, Kafka and PostgreSQL. Each contract records its source, inputs and exclusions.
- Added an offline demo, a searchable report, [the captured comparisons](docs/results.json) and [steps to reproduce them](docs/upstream.md). The run covers 71,007 inputs, including every byte pair for the SQLite page-size decoder.
- Added small upstream adapters, a batched demo runner and regression checks. The public adapter interface still accepts one flat JSON object per line.
- Kept the original single-contract shortcuts, including `intent explain sqlite hi=0 lo=1`. Use `intent list sqlite` for the suite and `intent explain sqlite.page-size hi=0 lo=1` for an unambiguous reference.
- Added an Apache-2.0 license, contribution guide, issue forms and a CI workflow.

The preview checks deterministic scalar outputs over finite inputs. Human review of the contracts is pending. A separate machine-code proof applies only to the 44-byte SQLite page-size decoder. No full system equivalence or performance claim is made.

## 0.1.0 · Prototype

Introduced the local CLI for writing contracts, comparing programs over JSON Lines, testing examples against mutations and recording review decisions.

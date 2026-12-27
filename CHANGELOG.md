# Intent Engine releases

## 0.5.0 · Check a rewrite on every change

- Run `intent verify RULE --old "OLD" --new "NEW"` to compare the old program, the new program and the rule together. Supply a digest from trusted CI with `--pin` to detect edits to the contract. A pinned check can run after the original program retires.
- Use `intent clarify A B` to check both interpretations, challenge their examples and see where they disagree.
- [Replay the same-model SQLite trial](examples/sqlite-rewrite/README.md). Both final ports passed 9,637 independent cases. See a later regression blocked even after a simulated local reapproval.

- Reproduce a [SQLite substring port](examples/sqlite-substr/README.md) that passed 1,445 checks and crashed on a literal Unicode separator. The rewrite skill now asks for an independent check beyond the contract.
- Replay failing strings with embedded NUL or line breaks using `intent explain --input-json`. Diagnostic commands retain explicit contract paths.
- [Run a control experiment](adapters/zerolang/README.md#can-a-wrong-decoder-pass-a-proof) where a solver proves a decoder against a mistaken spec and SQLite exposes the mistake.

## 0.4.0 · Intent for Codex

- Choose [one of four Codex skills](docs/codex.md) to understand existing code, encode a rule, check a rewrite or review a change. Install the plugin from this repository or open the checkout in Codex.
- Try all four tasks with the same [shipping policy](examples/shipping/README.md). Compare a Python function and a JavaScript port on 101 whole-dollar subtotals.
- Running `intent` now shows the main tasks and an ASCII wordmark in interactive terminals. The optional `intent demo` command still works.
- Comparison replays now retain explicit TOML file paths, including paths outside the current project's contracts folder.

## 0.3.0 · Guided examples

- Run `intent demo` from any directory. See where a Python rewrite diverges, why the result matters and how to fix it. Five bundled demos work without a local project or external services.
- Try or install the CLI with [uv](README.md#try-it). The wheel and zipapp both include the five demo contracts.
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

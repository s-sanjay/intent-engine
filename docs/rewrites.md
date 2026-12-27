# Running a rewrite

Start with a behavior that a caller can observe, then add one contract at a time. A passing bounded check does not establish correctness beyond the declared domain.

1. **Pick a boundary.** Pin an upstream version and a specific operation. Document what is excluded and how failures will be represented. Write down any open choices in `questions`.
2. **Get independent examples.** Use upstream fixtures, a reference implementation or a domain expert. Keep expected answers independent of the expression you intend to test. Include an example that a plausible but wrong implementation would fail.
3. **Write the rule.** Define a small finite domain and disjoint guards. Run `intent check` and `intent challenge --strict`. For every survivor, check the distinguishing input against the source before adding it. Narrow the model only when the excluded behavior is genuinely out of scope.
4. **Review the meaning.** Read `intent show`. Use `intent diff` against the previous contract. Decide if new or removed inputs are intentional. Record approval when ready.
5. **Run both sides.** Give the old and new implementation the same JSON Lines input through separate adapters. Check outputs and retain evidence for both. Keep timestamps, implementation revision, benchmark settings and formal receipts alongside the contract digest.
6. **Measure the matching path.** Benchmark only after both outputs and operating conditions agree. Use an in-process harness for small routines. The JSON Lines adapter is designed for conformance. Avoid timing its serialization as a proxy for database performance.

## Further milestones beyond the preview

| Project | Starter operation | Follow-up | What needs more machinery |
|---|---|---|---|
| SQLite | Page size | Bounded varint value, consumed length and truncation | Multi-output relations, memory framing and recovery traces |
| Tantivy | Token length cutoff | Token filtering across Unicode boundaries | Streams, token positions and offsets |
| Lucene | Fuzzy edit budget | Expanded fuzzy terms in a small index | Set equality, ranking ties and floating-point policy |
| Kafka | Final keyed routing arithmetic | Serialized keys and end-to-end partition selection | Byte strings, broker state, ordering and retries |
| PostgreSQL | Signed remainder | Include SQLSTATE and NULL behavior | Tagged results, transactions, isolation and concurrency |

For a finite-state experiment now, model current state and a single event as input columns and return one next-state label. It checks individual transitions. Multi-step histories, fairness and crash recovery need separate analysis.

## Reproduce the missing Lucene example

The initial seven examples accepted a mutated guard that added a length where it should have multiplied. With a minimum similarity of 0.25 and four code points, the alternative produced three edits. Lucene returned two. The eighth example records that observation.

Copy the Lucene contract to a scratch TOML file, remove the final example and run `intent challenge scratch.toml --strict`. Intent reports the surviving change and the input that separates the two rules. Restore the example and rerun the same check.

## Using coding agents

Ask a requirements author to draft a contract using only the pinned requirement. Give a second author the source and input domain to collect concrete outputs without seeing the candidate expression. Have the rewrite implementer work against the reviewed contract and leave the fixtures unchanged. When implementations disagree, investigate before editing either side. Keep review and the final approval under human control.

---
name: zero-intent
description: Review a native Zerolang proof for gaps against existing documented behavior or public examples. Use for Zero spec review and proof-backed rewrites.
---

Start with an existing native spec, an unchanged routine and independently sourced expectations. Record the repository revision and the sources of expected outputs. Keep all originals intact.

1. Read the routine's intent and the scope of its contract. Identify deliberately unspecified outcomes.
2. Run `zero-intent check BUNDLE --evidence FRESH_DIR`. For a change review, run `zero-intent ci --base BASE_REF --evidence FRESH_DIR` from the catalog repository root. It also replays the base examples when they change. In this checkout use `./zerolang/zero-intent` directly. For standalone functions use explicit `--spec`, `--hex`, `--target`, `--cases` and any required `--func`, `--contract` or `--hints` flags. Use `zero-intent check --help` to confirm the available flags.
3. For each completed review (including the numbered current and base directories in CI), read `receipt.json` before interpreting `report.json`. Exit 2 means the review did not complete. Report a failed proof separately and preserve the diagnostic. Exit 0 only covers candidates tested.
4. On exit 1, show one input, the expected answer, the alternatives that satisfied Zero and the precise missing condition. Check that the alternatives really conflict with the documented behavior. Treat a rounding probe as a hypothesis and check caller bounds.
5. Separate permitted outputs from observed executions. Distinguish a partial contract from a faulty implementation. Keep upstream code and contracts unchanged during discovery. Offer a minimal rule change for review and repeat the same cases after an approved fix.

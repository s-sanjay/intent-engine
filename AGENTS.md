# Working with Intent

Use Python 3.11+ and run commands from the repository root. Read CONTRIBUTING.md before making a contribution. The core engine uses only the standard library.

- See [the Codex guide](docs/codex.md) for task-specific workflows. Use the repository skills in `.agents/skills/` for understanding, encoding, rewriting and reviewing code.
- For a Zerolang bundle, read `zerolang/README.md` and use `./zerolang/zero-intent check BUNDLE` with Zero and Z3 on PATH.
- Run `python3 -m intent list` and `python3 -m intent show PROJECT.OPERATION` to inspect the contract, evidence and source.
- For a new requirement, use `python3 -m intent init PROJECT.OPERATION` and replace the sample behavior. Record unresolved assumptions under questions.
- Derive witnesses from the upstream source or a separate implementation. Check the data type, units, error policy and exclusions. Never copy expected outputs from the implementation being tested.
- Run `python3 -m intent challenge PROJECT.OPERATION --strict` and replay counterexamples with `python3 -m intent explain PROJECT.OPERATION name=value`.
- Compare a trusted implementation with `python3 -m intent compare PROJECT.OPERATION -- PROGRAM`. When a rewrite disagrees, preserve the original contract and isolate the smallest difference before proposing any revision.
- Run `python3 -m unittest discover` and `python3 -m intent challenge --strict` before submitting.

Keep approvals with human reviewers. Distinguish finite-domain agreement, upstream comparisons and any external formal proofs in the final report.

---
name: review
description: Review a patch or contract change for unintentional behavior differences using Intent. Use for regression review, checking a refactor, comparing two versions of a rule, or finding a concrete counterexample. Report findings without changing the work.
---

# Review a change

1. Identify the requested base and candidate. Inspect the diff and related tests, source requirement and contracts. If the base is unavailable, state what is missing. Do not change branches or discard working edits.
2. Read the [engine guide](../../references/engine.md). For changed contracts, validate both versions separately and use `diff` on their TOML paths. A temporary copy of the old file can come from `git show` at the given revision. Distinguish changed answers from newly added or removed inputs. Read the prose and exclusions even when answers agree.
3. For code changes, compare both trusted implementations against the same unchanged contract where possible. Use isolated fixtures. Do not execute unreviewed code from a proposed patch. If the proposed change edits the oracle too, look for an independent source and run the old rule against the new code when meaningful.
4. For each material regression, give the file and line, a reproducing input, expected and actual output, impact and supporting command. Separate intended policy changes from regressions. If you found none, report the checks that passed and any missing coverage.

Keep the review read-only. Never change a contract, write an approval, merge a PR or post a review in response to this skill alone.

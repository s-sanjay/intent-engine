---
name: encode
description: Turn a product rule, prose requirement, or deliberately preserved code behavior into an Intent TOML contract with independent examples. Use for encoding behavior, specifying boundaries, and testing whether examples catch a wrong rule.
---

# Encode behavior

1. Identify one observable decision. Record its source, units, accepted inputs, result type and exclusions. Distinguish an owner's requirement from observed legacy behavior. Keep any unresolved interpretation in `questions`.
2. Read the [engine guide](../../references/engine.md). Find an existing contract before scaffolding one. Preserve unrelated edits. If the request is only for a draft in chat, show the proposed contract without changing files.
3. Choose examples from the stated requirement, a separate reference or existing fixtures before implementing the rule. Include both sides of a boundary and the exact boundary. Never take expected values from the candidate rewrite. If two plausible interpretations remain, surface the input that separates them.
4. Write a small, explicit domain and one deterministic result. Replace every starter field, including its source, scope and examples. Check that each input selects a single rule and every reachable rule has a passing example.
5. If a requirement admits two readings, write both as drafts over the same inputs. When available, get the second reading from a separate author who has only the original request and input domain. Run `intent clarify a.toml b.toml` and show the smallest clear example where the answers differ. Ask the owner which answer is right. Keep unresolved questions visible even when the drafts agree.
6. Run `check` and `challenge --strict`. Investigate surviving mutations using the cited source. Preserve uncertainty when the source cannot decide. Rerun after any revisions.

Return the contract location, one boundary example, coverage and unresolved questions. State whether the examples were independently checked. Leave approval to a human.

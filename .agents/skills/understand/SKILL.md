---
name: understand
description: Trace a specific decision in existing code with Intent. Use when someone asks how a function behaves, why a result occurs, or what a rewrite needs to preserve. Keep the investigation read-only.
---

# Understand code

Start with the caller's question. Give the answer in one sentence before showing evidence.

1. Locate the entry point, the decision and one relevant caller. Read the tests, product rule and any existing Intent contract. Cite file paths and line numbers. Follow unit conversions, defaults and error handling that affect the answer.
2. Pick two inputs that differ in one meaningful detail. For a threshold of 50, use 49 and 50. Trace each to an output. Run an existing trusted, side-effect-free test when helpful. Label a hand trace as an inference.
3. If there is a contract, follow the [engine guide](../../references/engine.md) to run `show` and `explain` on the two inputs. If a trusted adapter exists, compare the implementation too. The contract tells you what was specified. Only the implementation or its tests tell you what happens in practice.
4. Report a small input and result table, the branch responsible, any conflicting evidence, and one limit of the analysis. If the requirement is missing, describe current behavior and identify what a maintainer still needs to decide.

Leave project files untouched. Do not create a contract or rewrite the function during an explanation request.

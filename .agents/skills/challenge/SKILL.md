---
name: challenge
description: Find one behavior the existing tests or examples leave undecided. Use when someone asks what the tests missed, what change would slip through, or which input distinguishes two plausible rules. Works from ordinary code, a product rule or a few examples. No Zerolang setup or contract file required.
---

# Find a missing test

Keep the review read-only. Start from the smallest decision relevant to the request.

1. Identify the behavior, valid inputs and units. Read the existing tests and the requirement or original implementation if available. Separate the rule someone wants from the cases their tests actually cover. Never invent expectations to fill a hole.
2. Try one plausible edit such as including a boundary, excluding it, changing a default or swapping an empty value for a missing one. Discard the edit if an existing example already catches it. Look for the simplest valid input where the two readings disagree.
3. Check the evidence. For an existing Intent contract use `intent challenge PATH --strict`. For a yes/no rule on one integer, use the command below if available, substituting the real rule and examples. With other code, trace the two readings or use a trusted, isolated test runner on a temporary copy. Do not run unreviewed project code or change the working tree.
4. Lead with the missing input, the two outcomes and the test worth adding. Cite the source for the expected result. If the source is ambiguous, ask which result the owner wants. Say which checks ran, and distinguish a hand trace from an executed test. A passing sample cannot show that the suite covers every behavior.

## Example

Free shipping starts at $50. The tests cover $49 (no) and $51 (yes). With the current Intent CLI, run

```sh
intent challenge --rule 'x >= 50' --no 49 --yes 51
```

Both `x >= 50` and `x > 50` fit. At $50 the first ships free and the second charges shipping. "Starts at $50" includes $50, so the missing assertion is that a $50 order ships free.

Use the project’s pinned CLI if it supports this command. With uv and Git, you can also use the [pinned command](../../references/engine.md). The numeric search covers only the inclusive span of the supplied examples. If the checker is unavailable, explain the reasoning by hand. Do not claim the project’s test suite passed unless you ran it.

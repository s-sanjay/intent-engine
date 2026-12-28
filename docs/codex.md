# Use Intent in Codex

## Install the plugin

In a terminal with the Codex CLI, run

```sh
codex plugin marketplace add s-sanjay/intent-engine --ref main
codex plugin add intent@intent-engine
```

Open a new Codex session in your project. You can use the five everyday skills without Zero or Z3. If you're already in the Intent repository, Codex can use the [skills in this checkout](../.agents/skills) directly.

## Find a missing test

> $intent:challenge Free shipping starts at `$50`. We test `$49` and `$51`. What could we break without noticing?

Both `>= 50` and `> 50` fit those tests. The one order they disagree about costs exactly $50.

Try it on your own code. The [challenge skill](../.agents/skills/challenge/SKILL.md) reads the rule and tests, then looks for one input that separates two possible behaviors. It leaves your files alone. You can start with a sentence, a function or a test file. No contract file is required.

> $intent:challenge Read the checkout code and its tests. Find one missing case. Give me the assertion you’d add and tell me which checks you ran.

For a [yes/no rule on one integer](contracts.md#try-a-rule-without-a-file), you can run the checker yourself with uv and Git.

```sh
uvx --from git+https://github.com/s-sanjay/intent-engine@main intent challenge --rule 'x >= 50' --no 49 --yes 51
```

The command needs no model. A hand trace in Codex is a suggestion until you run the relevant tests.

## Review a proved Zerolang spec

Only this skill needs the [Zero tools](../zerolang/README.md#install). Install `zero-intent`, Zero and Z3 and put them on PATH.

> $intent:zero-intent Check my existing bundle with its own public cases. Show one input where Zero accepts two different answers. Leave the code and spec untouched.

> $intent:zero-intent Review catalog changes since origin/main. Replay the original examples if they changed. Show me which answers a proof still allows.

For every pull request, [run the same checker without Codex](../zerolang/README.md#check-every-pull-request).

## Work through the shipping example

The following prompts use the [shipping exercise](../examples/shipping/README.md) in this repository. The Python checks need Python 3.11 or later. The JavaScript port also needs Node.js. In another project, use the same prompts with your own paths.

## Understand code

**You inherited a checkout function and need to explain it before editing anything.**

```text
$intent:understand Trace ships_free in examples/shipping/original.py.
What happens at $49, $50 and $51? Cite the deciding line. Leave the files untouched.
```

Look for a short answer grounded in the code. The function uses `>=`, so only $49 pays for shipping. The [contract](../examples/shipping/intent.toml) also includes $50. The code tells you what happens today. The policy tells you what should happen.

## Encode behavior

**You want a product decision to survive the next refactor.**

```text
$intent:encode Turn examples/shipping/policy.md into a draft contract named
checkout.shipping in contracts/. Use whole-dollar subtotals from 0 through 100.
Show which example catches a change from >= to >. Leave approval to me.
```

You should get a TOML file you can review, examples for both sides of the threshold, and a mutation check. The test for exactly $50 is essential. Examples at $49 and $51 alone would allow the wrong comparison. Inspect the checked-in [worked solution](../examples/shipping/intent.toml) independently. Resolve genuine ambiguities with the policy owner.

## Rewrite code

**You need a JavaScript implementation with the same behavior as Python.**

```text
$intent:rewrite Port ships_free in examples/shipping/original.py to a new
examples/shipping/candidate.mjs. Compare both programs against
examples/shipping/intent.toml and report their match counts. Keep the contract fixed.
```

Look for `intent verify RULE --old "REFERENCE" --new "CANDIDATE"` in the run log. Expect separate results for the original and candidate. Each should match all 101 whole-dollar inputs. If the original fails, investigate the discrepancy before treating the behavior as a requirement. Cents, discounts and fee amounts are outside this check.

For a real port with a surprise, [try SQLite substr](../examples/sqlite-substr/README.md). The first port passed every contract case and crashed on a valid JSON string. The example includes the original agent workflow, first attempt, fix and independent checks.

## Review a change

**You want to know who is affected by a small edit.**

```text
$intent:review Compare examples/shipping/rewrite.mjs with and without --broken
against examples/shipping/intent.toml. Give one input, expected result, actual
result and customer impact. Do not edit files.
```

The deliberately broken branch returns `false` at $50. The rule expects `true`. [Reproduce the mismatch](../examples/shipping/README.md#check-the-rewrite) or adapt the prompt to review a real diff. If a change edits both code and policy, compare the old and new rules separately with `intent diff`.

## Clarify an ambiguous rule

```text
$intent:encode Does start zero mean the first character, or does it
consume one position before the string? Draft both interpretations.
Show me one input that distinguishes them. Leave approval to me.
```

In the checkout you can run `python3 -m intent clarify examples/sqlite-rewrite/intent.toml examples/sqlite-rewrite/clamp.toml`. The tool checks the two written interpretations. You can use different people or models to prepare them independently. Agreement on a finite set still leaves the human decision open.

## What to trust

- The skills guide Codex. Read the source and review any adapter before running it with local permissions.
- `explain` evaluates a rule. `challenge` checks how well examples distinguish alternative rules. `compare` runs a program against that rule.
- Ask for commands, inputs, results and limits. An example the agent only reasoned through is still untested. A passing check is limited to the stated inputs. Keep the final decision about the requirement with a person.

[Contract format](contracts.md) · [Other projects](examples.md) · [Give feedback](https://github.com/s-sanjay/intent-engine/issues/new?template=feedback.yml)

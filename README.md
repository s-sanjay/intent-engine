<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/brand/intent-dark.svg">
  <img src="docs/brand/intent.svg" width="340" alt="Intent">
</picture>

**Give Codex a rule to check when it changes your code.** You or Codex write the requirement as an executable contract. Intent shows the exact input where a rewrite behaves differently.

## Use Intent to

| Your goal | Ask Codex |
|---|---|
| [Rewrite code](docs/codex.md#rewrite-code) | `$intent:rewrite Port ships_free to JavaScript. Check both versions against the shipping rule.` |
| [Understand code](docs/codex.md#understand-code) | `$intent:understand Why does a $50 order ship free? Show me the branch that decides.` |
| [Encode behavior](docs/codex.md#encode-behavior) | `$intent:encode Turn the free-shipping policy in policy.md into a contract. Test the exact threshold.` |
| [Review a change](docs/codex.md#review-a-change) | `$intent:review Check this diff. Which customers would now pay for shipping?` |

## Add to Codex

```sh
codex plugin marketplace add s-sanjay/intent-engine --ref v0.4.0
codex plugin add intent@intent-engine
```

Open Codex in your project. Type `$` and choose an Intent skill. The plugin can use [uv](https://docs.astral.sh/uv/) and Git to run checks on demand. [Setup and first prompts](docs/codex.md)

## How it works

The [policy](examples/shipping/policy.md) says **orders of $50 or more ship free**. A JavaScript rewrite drops one character.

```diff
- subtotal >= 50
+ subtotal > 50
```

Tests at $49 and $51 pass either way. **Intent can find the missing $50 case before you run the rewrite.**

| Technique | What happens in checkout |
|---|---|
| **Boundary testing** | Use the policy to decide what should happen just below, at, and above $50. |
| **Exhaustive checking** | `intent check` evaluates all 101 whole-dollar subtotals from $0 through $100 and flags missing or conflicting rules. |
| **Mutation testing** | `intent challenge` temporarily changes `>=` to `>`. If your examples miss the change, it finds a counterexample where the rules disagree. |
| **Differential testing** | `intent compare` checks each program against the same contract. Python matches 101/101. The JavaScript port matches 100/101 and charges shipping at $50. |

[See how Intent finds the missing case](examples/shipping/README.md#find-a-missing-example) · [Run the rewrite](examples/shipping/README.md#check-the-rewrite) · [Explore 50 more examples](docs/examples.md)

<details>
<summary>How do I review a rule change?</summary>

Use `intent explain` to see which rule decided a case. Use `intent diff` to compare two contracts and see which inputs were added, removed, or now get a different answer.

A [human approval](docs/contracts.md#review-and-automation) records a fingerprint of the contract. Editing its intent, examples, or rules makes that approval stale, even if the outputs stay the same. Review changes to external policy documents separately.

</details>

## Use the CLI directly

```sh
uv tool install git+https://github.com/s-sanjay/intent-engine@v0.4.0
intent init checkout.shipping
```

Replace the starter in `contracts/checkout/shipping/intent.toml` with your rule and independent examples. Run `intent challenge checkout.shipping` to see which rule changes your examples would miss. Use [`intent compare`](docs/contracts.md#compare-a-program) to check an implementation in any language.

<details>
<summary>Just exploring? Try a guided example without a checkout.</summary>

```sh
uvx --from git+https://github.com/s-sanjay/intent-engine@v0.4.0 intent demo sqlite
```

The optional walkthrough compares two small Python implementations against a bundled rule. Try `tantivy`, `kafka`, `lucene` or `postgres` too. [Download the interactive walkthrough](https://github.com/s-sanjay/intent-engine/releases/download/v0.4.0/intent-demo-0.4.0.html) to explore the recorded results offline.

</details>

### What does a pass mean?

A passing comparison means the implementation matched the rule on the inputs you chose. You still decide whether the rule captures your intent. The [reference comparisons](docs/upstream.md) cover 71,007 inputs across 50 contracts, all pending human review. A separate [formal proof with Zerolang and Z3](adapters/zerolang/README.md) covers one SQLite decoder.

[Contribute](CONTRIBUTING.md) · [Give feedback](https://github.com/s-sanjay/intent-engine/issues/new?template=feedback.yml) · [Contract syntax](docs/contracts.md) · [Rewrite guide](docs/rewrites.md) · [Security](SECURITY.md) · [Apache-2.0](LICENSE)

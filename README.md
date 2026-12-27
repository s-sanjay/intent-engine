<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/brand/intent-dark.svg">
  <img src="docs/brand/intent.svg" width="340" alt="Intent">
</picture>

**Give Codex a rule to check when it changes your code.** Intent turns a requirement into an executable contract and shows the exact input where a rewrite behaves differently.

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

## What does Intent catch?

The policy says **orders of $50 or more ship free**. A JavaScript port changes one character.

```diff
- subtotal >= 50
+ subtotal > 50
```

The port agrees on 100 out of 101 whole-dollar subtotals. **The one miss charges shipping on a $50 order.** Restore `>=` and all 101 checks pass.

[Run the Python → JavaScript example](examples/shipping/README.md) · [Read the contract](examples/shipping/intent.toml) · [Explore 50 more examples](docs/examples.md)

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

The implementation matched the rule on the inputs you chose. You still decide whether the rule captures your intent. The [reference comparisons](docs/upstream.md) cover 71,007 inputs across 50 contracts, all pending human review. A separate [formal proof](adapters/zerolang/README.md) covers one SQLite decoder.

[Contribute](CONTRIBUTING.md) · [Give feedback](https://github.com/s-sanjay/intent-engine/issues/new?template=feedback.yml) · [Contract syntax](docs/contracts.md) · [Rewrite guide](docs/rewrites.md) · [Security](SECURITY.md) · [Apache-2.0](LICENSE)

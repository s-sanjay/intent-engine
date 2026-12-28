<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/brand/intent-dark.svg">
  <img src="docs/brand/intent.svg" width="340" alt="Intent">
</picture>

## Zero proves your code satisfies its specification.

**Intent shows you what your specification forgot.**

Where does the extension start in `a.tar.gz`? Zerolang’s [`ext_off` routine](https://github.com/vercel-labs/zerolang/tree/2396921b36497f7e0b954c6c7651432b06757849/catalog/path/ext_off@0.0.0) returns `5`, the position of the last dot. Its test expects `5`. Its **spec also accepts `-1`**, meaning “no extension.”

The shipped code passes its tests. The gap is in what the proof guarantees.

```text
$ zero intent check catalog/path/ext_off@0.0.0
zero prove  PROVED  (linux-x86_64)
intent      5 of 10 examples also accept a wrong answer
  Returning -1 every time satisfies the spec on all 10 examples.
```

[Install with uv](zerolang/README.md#install) · [Reproduce this check](zerolang/README.md#check-a-real-bundle) · [Add to CI](zerolang/README.md#check-every-pull-request)

Intent runs a fresh proof, keeps the input fixed and asks Zero’s own evaluator which other answers the spec permits.

**What changed when we strengthened the specs?** Across four path routines, **30 of 41 examples** also accepted a wrong answer on each architecture. After [the changes](zerolang/FINDINGS.md#stronger-path-specs-on-x86-64-and-arm64), all eight original routines still proved. The count fell to **0 of 41** on both x86-64 and ARM64.

A count of zero means no gap surfaced among the answers tested. The spec may still be incomplete.

### Why use Intent after the first review?

A prompt works for a one-time check. Intent checks every new or changed catalog spec on each pull request without calling a model.

```sh
zero-intent ci --base origin/main
```

If the pull request edits the examples, Intent also replays the originals from the base branch. [Make the check required](zerolang/README.md#check-every-pull-request) to block changes that permit a conflicting answer or can’t be checked.

[Explore the findings](zerolang/FINDINGS.md) · [Use `$intent:zero-intent` in Codex](docs/codex.md#review-a-proved-zerolang-spec) · [Standalone Intent](https://github.com/s-sanjay/intent-engine/tree/v0.5.0)

<details>
<summary>Standalone Intent v0.5.0 guide</summary>


**Keep the behavior you reviewed, even after the original code is gone.**

Intent is a small, standalone checker with prompts for coding agents. Use any model, or write the rule yourself. Run the same check on every change without calling a model.

## Why use Intent if a good prompt works?

We gave two fresh Codex agents the same SQLite rewrite. Both final JavaScript ports passed **9,637 independent cases**. The prompt alone produced a good fuzzer. We kept it.

Then we changed one line. The saved fuzzer caught the regression. So did a 12-case Intent rule with no SQLite dependency. When we changed the rule to excuse the bug, the independently pinned check rejected it before running the code.

```text
substr('abc', 0, 2)
    SQLite     "a"
    Rewrite    "ab"
    Rule       "a"
```

[Run the experiment](examples/sqlite-rewrite/README.md) · [Inspect the rule](examples/sqlite-rewrite/intent.toml) · [Read the two prompts](examples/sqlite-rewrite/README.md#same-model-same-task)

**Who controls the rule?** A local `approve` records a decision. Anyone who can edit that file can replace it. Give CI the reviewed digest independently and protect the check itself. [See the CI job](.github/workflows/rewrite.yml) · [How to enforce it](docs/contracts.md#keep-a-decision-across-changes)

## Try it

With Python 3.11+, [uv](https://docs.astral.sh/uv/) and Git, install the CLI in any project.

```sh
uv tool install git+https://github.com/s-sanjay/intent-engine@v0.5.0
intent init checkout.shipping
```

Replace the sample with a rule and examples from the original program or policy. [Contract guide](docs/contracts.md)

For a complete example in this checkout, use Node.js 24 and Python 3.12. This command runs a real SQLite query and a JavaScript port on the same inputs, then checks each against the rule.

```sh
cd examples/sqlite-rewrite
intent verify intent.toml --old "python3 original.py" --new "node guided/candidate.cjs"
python3 replay.py --with-fuzzer
```

The replay creates a temporary Git repository, tries two bad changes and a correction, and checks which commits reach the accepted branch. It uses a test review record and leaves your Git state alone.

## One rule, two readings

Does a start of zero mean “start at the first character” or “spend one position before it”? Both interpretations pass their own examples. See where they differ.

```sh
intent clarify intent.toml clamp.toml
```

```text
{"length":1,"start":0,"text":"abc"}   A → ""     B → "a"
{"length":2,"start":0,"text":"abc"}   A → "a"    B → "ab"
{"length":3,"start":0,"text":"abc"}   A → "ab"   B → "abc"
```

The command exits 1 on disagreement. It checks both drafts for gaps, changes individual rules to test the examples, and compares the answers on every declared input. You decide which reading to keep.

## Which command do I need?

| Goal | Command |
|---|---|
| Check the old and new programs together | `intent verify RULE --old "OLD" --new "NEW"` |
| Keep checking after retiring the original | `intent verify RULE --pin "$REVIEWED_DIGEST" --new "NEW"` |
| Find where two interpretations disagree | `intent clarify A B` |
| Find missing examples by changing rules | `intent challenge RULE --strict` |
| Check one program | `intent compare RULE -- PROGRAM` |
| Compare only the mappings of two rules | `intent diff A B` |
| Read a rule and its full review digest | `intent show RULE` |

[See all commands](docs/contracts.md) · [Explore 50 examples](docs/examples.md) · [Try the shipping exercise](examples/shipping/README.md)

## Optional Codex plugin

```sh
codex plugin marketplace add s-sanjay/intent-engine --ref v0.5.0
codex plugin add intent@intent-engine
```

Open a new session and choose a skill with `$`.

| Your goal | Ask Codex |
|---|---|
| [Rewrite code](docs/codex.md#rewrite-code) | `$intent:rewrite Port this function to JavaScript. Run both versions on the same inputs.` |
| [Understand code](docs/codex.md#understand-code) | `$intent:understand Which branch makes a $50 order ship free?` |
| [Encode behavior](docs/codex.md#encode-behavior) | `$intent:encode Show me where two readings of this policy disagree.` |
| [Review a change](docs/codex.md#review-a-change) | `$intent:review Which customers would now pay for shipping?` |

[Setup and worked prompts](docs/codex.md) · [Read the original Unicode bug report](examples/sqlite-substr/README.md)

## What does a pass mean?

The programs agreed with the rule on the specified inputs. People still need to review the rule, the examples, and what the check leaves out. A small rule and a broad fuzzer work well together.

For a routine that needs a mathematical proof, the optional [Zerolang and Z3 example](adapters/zerolang/README.md) covers a 44-byte SQLite page-size decoder. It uses a separate formal specification.

[Contribute](CONTRIBUTING.md) · [Give feedback](https://github.com/s-sanjay/intent-engine/issues/new?template=feedback.yml) · [Rewrite guide](docs/rewrites.md) · [Security](SECURITY.md) · [Apache-2.0](LICENSE)

</details>

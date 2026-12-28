<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/brand/intent-dark.svg">
  <img src="docs/brand/intent.svg" width="340" alt="Intent">
</picture>

## Intent shows you what your specification forgot.

Zero proves your code follows the spec. Intent checks whether the spec also allows a wrong answer.

In a file path, `..` means “go up one folder.” Zerolang’s [`has_dotdot`](https://github.com/vercel-labs/zerolang/tree/2396921b36497f7e0b954c6c7651432b06757849/catalog/path/has_dotdot@0.0.0) looks for that step. For `../a`, the code says **yes**. So does the test.

The [original spec](https://github.com/vercel-labs/zerolang/blob/2396921b36497f7e0b954c6c7651432b06757849/catalog/path/has_dotdot@0.0.0/spec.json) never checks for `..`. It allows either answer for any nonempty path. **A function that always says “no” would satisfy it.**

The shipped code passes its tests. The gap is in what the proof guarantees.

[Install with uv](zerolang/README.md#install) · [Try it](zerolang/README.md#check-a-real-bundle) · [Add to CI](zerolang/README.md#check-every-pull-request) · [Use `$intent:zero-intent` in Codex](docs/codex.md#review-a-proved-zerolang-spec)

### How does Intent find a gap?

Take [`ext_off`](https://github.com/vercel-labs/zerolang/tree/2396921b36497f7e0b954c6c7651432b06757849/catalog/path/ext_off@0.0.0). It finds the dot before the file extension. In `a.tar.gz`, that’s the dot before `gz`.

```text
a.tar.gz
     ^ position 5, counting from 0
```

The test expects `5`. After `zero prove` passes, Intent keeps the filename fixed and asks Zero’s `spec-eval` to check `-1` and each number from `0` through `8`. The original spec accepts both `5` and `-1` (“no extension”).

```text
$ zero-intent check catalog/path/ext_off@0.0.0
Proof passed (linux-x86_64).
The spec allows a wrong answer in 5 of 10 examples.
It accepts -1 for all 10 inputs.
  path="a.tar.gz"  expected 5, spec also accepts -1
Use --all to see all 5 examples.
```

### What did the stronger specs change?

Across four path routines, the original specs allowed a wrong answer in **30 of 41 examples**. With [our proposed changes](https://github.com/vercel-labs/zerolang/pull/1307), that fell to **0 of 41** on both x86-64 and ARM64. All eight routines still passed `zero prove` with the original machine code.

That zero covers only the inputs and answers we tried. Other gaps may remain.

### Check every pull request

```sh
zero-intent ci --base origin/main
```

Intent checks new and changed specs without an AI model. If someone edits the examples too, it also checks the originals from the base branch. [Require the check](zerolang/README.md#check-every-pull-request) to block a change when a wrong answer slips through.

[Full results](zerolang/FINDINGS.md) · [Contribute](CONTRIBUTING.md) · [Standalone Intent v0.5.0](https://github.com/s-sanjay/intent-engine/tree/v0.5.0) · [Apache-2.0](LICENSE)

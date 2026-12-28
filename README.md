<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/brand/intent-dark.svg">
  <img src="docs/brand/intent.svg" width="340" alt="Intent">
</picture>

## Intent shows you what your specification forgot.

In the case of `has_dotdot`, it was the dots.

Give Zerolang’s [`has_dotdot`](https://github.com/vercel-labs/zerolang/tree/2396921b36497f7e0b954c6c7651432b06757849/catalog/path/has_dotdot@0.0.0) the path `../a` and it returns `1` (“yes, this path goes up a directory”).

Now suppose I submit a PR “optimizing” the whole function down to `return 0`. I’d fail [five of the eleven tests](https://github.com/vercel-labs/zerolang/blob/2396921b36497f7e0b954c6c7651432b06757849/catalog/path/has_dotdot@0.0.0/tests/public.json) and still satisfy the [original spec](https://github.com/vercel-labs/zerolang/blob/2396921b36497f7e0b954c6c7651432b06757849/catalog/path/has_dotdot@0.0.0/spec.json).

The spec says to return `0` for an empty path. For any other path, `0` or `1` will do. You don’t even have to read the path.

We wrote Intent to ask one more question after `zero prove` succeeds. **What else would the spec have accepted?**

[Install with uv](zerolang/README.md#install) · [Try it](zerolang/README.md#check-a-real-bundle) · [Add to CI](zerolang/README.md#check-every-pull-request) · [Use `$intent:zero-intent` in Codex](docs/codex.md#review-a-proved-zerolang-spec)

### Try it on `a.tar.gz`

[`ext_off`](https://github.com/vercel-labs/zerolang/tree/2396921b36497f7e0b954c6c7651432b06757849/catalog/path/ext_off@0.0.0) finds the dot before the file extension. There are two dots here. We want the one before `gz`.

```text
a.tar.gz
     ^ position 5, counting from 0
```

Intent takes the filename and the expected answer (`5`) from the test. It keeps the filename, swaps in other answers and asks Zero’s `spec-eval` to check each one.

The original spec rejects `1`, the first dot. Fair enough. It’s perfectly happy with `-1`, though, which means **this file has no extension**.

```text
$ zero-intent check catalog/path/ext_off@0.0.0
Proof passed (linux-x86_64).
The spec allows a wrong answer in 5 of 10 examples.
It accepts -1 for all 10 inputs.
  path="a.tar.gz"  expected 5, spec also accepts -1
Use --all to see all 5 examples.
```

We [sent Zerolang a patch](https://github.com/vercel-labs/zerolang/pull/1307) for four path functions on x86-64 and ARM64. The code already did the right thing on all 41 examples, so we left the machine code alone. All eight proofs still pass.

Before the patch, we could get a wrong answer past the spec in **30 of 41 examples**. Afterwards, **0 of 41**. I’d be careful with that zero. We tried ten answers for `a.tar.gz`, for instance. We could still have missed something.

### Run it on pull requests

```sh
zero-intent ci --base origin/main
```

This checks new and edited specs without calling an AI model. If the PR also edits the tests, Intent runs the examples from the base branch too.

We tried putting the old `has_dotdot` spec back in a scratch checkout and deleting every test except the one for the empty path. That test passed, of course. [The CI check](zerolang/README.md#check-every-pull-request) still blocked the change.

[Full results](zerolang/FINDINGS.md) · [Contribute](CONTRIBUTING.md) · [Standalone Intent v0.5.0](https://github.com/s-sanjay/intent-engine/tree/v0.5.0) · [Apache-2.0](LICENSE)

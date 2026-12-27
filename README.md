<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/brand/intent-dark.svg">
  <img src="docs/brand/intent.svg" width="232" alt="Intent">
</picture>

**Find the input that breaks your rewrite.** Describe what your code should do in a small file called a contract. Intent checks your implementation against that contract and shows you where they disagree.

## Quick start

Try a search rewrite in one command with [uv](https://docs.astral.sh/uv/) and Git. No checkout or project setup needed.

```sh
uvx --from git+https://github.com/s-sanjay/intent-engine@v0.3.0 intent demo
```

Imagine porting a search box to Python. A user pastes `A B` with a **nonbreaking space**. The search index stored one term. Python’s `split()` turns it into two terms. The query can miss the very text the user copied.

| On that input | Terms | Across 12 separators |
|---|---|---|
| Tantivy’s rule | `A B` | Expected behavior |
| First rewrite | `A` and `B` | 8/12 match |
| Fixed rewrite | `A B` | **12/12 match** |

The fix is to split only on the five separators Tantivy uses. [See the exact rule](contracts/tantivy/whitespace/intent.toml) or [download the interactive demo](https://github.com/s-sanjay/intent-engine/releases/download/v0.3.0/intent-demo-0.3.0.html) and switch between the two versions offline.

## Install with uv

```sh
uv tool install git+https://github.com/s-sanjay/intent-engine@v0.3.0
intent demo sqlite
```

The CLI uses Python 3.11+ and has no runtime dependencies. Already cloned the repository? Run `uv tool install .` or skip installation with `python3 -m intent demo`.

## Pick one behavior you care about

| Try it | What could go wrong? |
|---|---|
| `intent demo sqlite` | A filter keeps a row that [SQL would drop](docs/examples.md#sqlite) because the exclusion list contains NULL. |
| `intent demo tantivy` | A pasted space [changes how many terms you search for](docs/examples.md#tantivy). |
| `intent demo lucene` | A phrase search [accepts words in reverse order](docs/examples.md#lucene) too easily. |
| `intent demo kafka` | A dashboard [mixes up metrics](docs/examples.md#kafka) for `orders.eu` and `orders_eu`. |
| `intent demo postgres` | A lookup [misses a padded ID](docs/examples.md#postgresql) after a column type changes. |

Each demo runs two small Python implementations against a bundled contract. [Browse all 50 examples](docs/examples.md) by input, result, and impact, or [reproduce the comparisons with the original libraries](docs/upstream.md).

## Check your own rewrite

```sh
intent init search.limit
intent explain search.limit available=5
```

The starter returns three results when five are available. In `contracts/search/limit/intent.toml`, replace that rule with the behavior you want. Add an example you know is right, then resolve the draft question.

Run `intent challenge search.limit` to see which changes to the rules your examples would miss. Then use `intent compare` to test a program in any language that reads and writes [one JSON object per line](docs/contracts.md#compare-a-program).

<details>
<summary>Try the starter with a working limit.py</summary>

Keep the original starter for this example. Save this as `limit.py`.

```python
import json, sys

for line in sys.stdin:
    available = json.loads(line)["available"]
    print(json.dumps({"output": min(available, 3)}))
```

```sh
intent compare search.limit -- python3 limit.py
```

All seven cases should match. Change `3` to `4` in the Python code and run it again to see which inputs break.

</details>

## What does a pass mean?

The implementation agreed with the contract on the inputs you chose. A person still needs to check that the rule captures the intended behavior. The [preview results](docs/results.json) cover 71,007 input combinations across 50 contracts, all pending human review. The [formal proof](adapters/zerolang/README.md) covers one SQLite page-size decoder.

## Contribute

[Bring a surprising input](CONTRIBUTING.md), [report a behavior difference](https://github.com/s-sanjay/intent-engine/issues/new?template=behavior.yml), or [tell us where you got stuck](https://github.com/s-sanjay/intent-engine/issues/new?template=feedback.yml).

[Contract syntax](docs/contracts.md) · [Rewrite guide](docs/rewrites.md) · [Coding agents](AGENTS.md) · [Security](SECURITY.md) · [Apache-2.0](LICENSE) · [Notice](NOTICE)

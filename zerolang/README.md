# Zero Intent

**Would your proof still accept the wrong answer?**

Run a fresh `zero prove`. Then ask Zero's own `spec-eval` to check each public example twice or more, keeping the input and memory fixed and changing only the proposed return value. The original code, contract, cases, hints and spec stay unchanged.

[Results from three repositories](FINDINGS.md) · [Checker](zero_intent.py) · [Reproduction script](replay.py)

## Install

Use Python 3.10+, [Zero](https://github.com/vercel-labs/zerolang/releases/tag/v0.18.2) and [Z3](https://github.com/Z3Prover/z3/releases/tag/z3-5.4.1) on your PATH. The tested combination is Zero 0.18.2 and Z3 5.4.1 on x86-64 Linux. The Python companion has no runtime packages or model calls.

```bash
git clone --branch zerolang/intent --single-branch https://github.com/s-sanjay/intent-engine.git
cd intent-engine
uv tool install ./zerolang
zero-intent check --help
```

For the shorter command, run `source zerolang/intent.sh` in Bash. That optional function routes `zero intent` to the installed companion and delegates other calls to the original Zero executable. It lasts for the current shell. Zero itself stays unchanged. To run from the checkout without installing, use `./zerolang/zero-intent`.

## Check a real bundle

From the checkout, with the optional Bash integration loaded, run

```bash
git clone --filter=blob:none --no-checkout https://github.com/vercel-labs/zerolang.git upstream-zero
git -C upstream-zero checkout 7972e54f2991707bd0208eb3491b60b7089c4100 -- catalog/path/ext_off@0.0.0
zero intent check upstream-zero/catalog/path/ext_off@0.0.0 --evidence ext-review
```

Expect exit 1. The spec accepts `5` and `-1` for `a.tar.gz`. It also accepts `3` and `-1` for `/a/.env`. The executable passed its proof. These are answers permitted by its specification.

To inspect the exact probes independently, run the evaluator again. Rejected alternatives normally give this command a nonzero exit. Inspect the individual rows.

```bash
d=upstream-zero/catalog/path/ext_off@0.0.0
zero --experimental=prove spec-eval --target linux-x86_64 \
  --contract "$d/contract.json" --spec "$d/spec.json" --cases ext-review/probes.json
```

## Check your own routine

Use a native x86-64 catalog folder, or supply the usual proof flags and a native `spec-eval` case file. For example, a Wasm bundle with an unsigned result could use

```bash
zero-intent check --target wasm32 --func sample --hex multiply.hex \
  --spec 260101.spec.json --cases cases.json --json
```

```json
{"cases":[{"name":"halfway","inputs":{"sum":130943},"expected":{"rounded":514}}]}
```

The explicit form also accepts `--contract`, `--hints`, and paired `--offset` and `--length`. Set `ZERO` to an absolute binary path if needed. With no cases in explicit mode, the checker only recognizes unsigned ceiling division written as `(x + (2^k - 1)) >> k`. It derives the first carry, proposes the mathematical and wrapping answers, and asks Zero to check both. A rounding assumption always needs review.

| Exit | Meaning |
|---|---|
| 0 | Fresh full proof. No conflicting answer found among the candidates checked. |
| 1 | At least one alternate answer passed, an example failed its postcondition, or the rounding probe needs review. |
| 2 | Review unavailable. Check the proof verdict, preconditions, input format or evaluator errors. |

Use `--evidence DIR` with a fresh directory for the input digests, native receipt, exact probes, evaluator responses and summary. Handle these files like your original test data. `--json` emits a machine-readable report on a completed review. In CI, treat either nonzero status as blocking until reviewed.

## Limits

- One integer return. The catalog adapter accepts pure routines with integer parameters and at most one whole, read-only buffer. Explicit cases use Zero's native input representation. Signed sentinels are sent as exact bit patterns.
- For each case the checker tries small indices up to the buffer length or `--limit` (default 32), neighbors of the expected value, sentinels and buffer boundaries within the supported return range. This is a bounded search. It keeps the expected memory fixed.
- Some specifications intentionally describe only a range or allow several outcomes. A witness identifies what the proof leaves open. A reviewer decides which behavior belongs in the contract.
- No natural-language equivalence claim, no whole-program verification and no upstream changes. The extension requires a fresh full Z3 proof. It refuses to count evaluation errors or failed preconditions as evidence.

## Replay the study

From the repository root, with Node.js 20+ in addition to the tools above, run `python3 zerolang/replay.py`. It requires network access to pinned raw GitHub files and a new `evidence/` directory. It checks the observed findings as regression tests, so the study succeeds when the individual exit statuses match the recorded results. It executes only the reviewed 12-byte Wasm body for the page-count cross-check. No upstream build scripts run. For local adapter tests use `python3 -m unittest discover -s zerolang -v`.

The [workflow](../.github/workflows/zerolang.yml) pins and checks both tool downloads, tests the uv entry point and uploads the evidence. [Codex skill](../.agents/skills/zero-intent/SKILL.md)

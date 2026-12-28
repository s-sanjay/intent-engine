# What a passing Zero proof leaves open

The file extension routine in Zerolang's catalog passed a fresh proof. The contract would also let it answer **“no extension” on every public example**. Four of the nine catalog specs reviewed permit a constant answer across their respective test sets.

[Native replay and CI summary](https://github.com/s-sanjay/intent-engine/actions/runs/52165024314) · [Download evidence while retained](https://github.com/s-sanjay/intent-engine/actions/runs/52165024314/artifacts/17998870269) · [Reproduce locally](README.md#replay-the-study)

## How we counted

We used Zero 0.18.2 and Z3 5.4.1, with `--no-cache`, on 13 unmodified routines from three public repositories. Twelve received full `PROVED` receipts. One known negative control was `REFUTED` and excluded from the review. No weaker specs or faulty implementations were generated. Only the proposed return value changes between probes. Zero judges each via `spec-eval`.

A flagged catalog case means **the published expected answer satisfies the spec and at least one different answer also satisfies it**. Several examples can expose the same gap. An intentionally partial proof may be doing exactly what its author intended.

## Zerolang catalog

The audit covers all nine x86-64 bundles with `spec.json` in the pinned [path](https://github.com/vercel-labs/zerolang/tree/7972e54f2991707bd0208eb3491b60b7089c4100/catalog/path), [str](https://github.com/vercel-labs/zerolang/tree/7972e54f2991707bd0208eb3491b60b7089c4100/catalog/str) and [time](https://github.com/vercel-labs/zerolang/tree/7972e54f2991707bd0208eb3491b60b7089c4100/catalog/time) directories. All 102 published answers were accepted. We inspected path first. We then [added the other two directories](https://github.com/s-sanjay/intent-engine/commit/e5e22afdb66470f3f092a70c34a3640f4b0a611e) without changing the checker or reading their expected outputs first. This is a selected sample.

| Proved routine | Cases with alternatives | Published answer | Also accepted |
|---|---:|---|---|
| [ext_off](https://github.com/vercel-labs/zerolang/blob/7972e54f2991707bd0208eb3491b60b7089c4100/catalog/path/ext_off@0.0.0/spec.json) | 5 / 10 | `a.tar.gz` → 5 | −1 |
| [dirname_len](https://github.com/vercel-labs/zerolang/blob/7972e54f2991707bd0208eb3491b60b7089c4100/catalog/path/dirname_len@0.0.0/spec.json) | 9 / 10 | `/a/b/c` → 4 | Every other value from 0 to 6 |
| [basename_off](https://github.com/vercel-labs/zerolang/blob/7972e54f2991707bd0208eb3491b60b7089c4100/catalog/path/basename_off@0.0.0/spec.json) | 6 / 10 | `/a/b/c///` → 5 | 0, 1, 3 |
| [has_dotdot](https://github.com/vercel-labs/zerolang/blob/7972e54f2991707bd0208eb3491b60b7089c4100/catalog/path/has_dotdot@0.0.0/spec.json) | 10 / 11 | `.` → 0 | 1 |
| [ascii_is_ident](https://github.com/vercel-labs/zerolang/blob/7972e54f2991707bd0208eb3491b60b7089c4100/catalog/str/ascii_is_ident@0.0.0/spec.json) | 0 / 12 | | |
| [ascii_trim_left](https://github.com/vercel-labs/zerolang/blob/7972e54f2991707bd0208eb3491b60b7089c4100/catalog/str/ascii_trim_left@0.0.0/spec.json) | 0 / 8 | | |
| [ascii_trim_right](https://github.com/vercel-labs/zerolang/blob/7972e54f2991707bd0208eb3491b60b7089c4100/catalog/str/ascii_trim_right@0.0.0/spec.json) | 0 / 7 | | |
| [is_leap_year](https://github.com/vercel-labs/zerolang/blob/7972e54f2991707bd0208eb3491b60b7089c4100/catalog/time/is_leap_year@0.0.0/spec.json) | 0 / 16 | | |
| [rfc3339_date_valid](https://github.com/vercel-labs/zerolang/blob/7972e54f2991707bd0208eb3491b60b7089c4100/catalog/time/rfc3339_date_valid@0.0.0/spec.json) | 0 / 18 | | |

### One finding you can check by hand

Read the [intent](https://github.com/vercel-labs/zerolang/blob/7972e54f2991707bd0208eb3491b60b7089c4100/catalog/path/ext_off@0.0.0/intent.md#L3-L6) and [cases](https://github.com/vercel-labs/zerolang/blob/7972e54f2991707bd0208eb3491b60b7089c4100/catalog/path/ext_off@0.0.0/tests/public.json#L55-L105). A dot must be strictly after the start of the last component. For `a.tar.gz` the answer is 5. For `/a/.env` it is −1.

The [first branch of the spec](https://github.com/vercel-labs/zerolang/blob/7972e54f2991707bd0208eb3491b60b7089c4100/catalog/path/ext_off@0.0.0/spec.json#L8-L22) accepts the all-ones bit pattern (−1) unconditionally. The second branch permits offset 3 in `/a/.env` because it sees a dot with no later slash or dot. It never requires that the preceding byte differ from a slash. Both discrepancies were accepted by the native evaluator.

A stronger rule could require −1 **if and only if** no qualifying dot exists. Otherwise require the last qualifying dot in the final component. The [original implementation](https://github.com/vercel-labs/zerolang/blob/7972e54f2991707bd0208eb3491b60b7089c4100/catalog/path/ext_off@0.0.0/src/x86_64/ext_off.hex) was proved as published. The alternatives above describe the spec's freedom. We did not observe the implementation returning them.

## After strengthening the four x86-64 path specs

We repeated the check on [upstream revision 2396921](https://github.com/vercel-labs/zerolang/tree/2396921b36497f7e0b954c6c7651432b06757849/catalog/path) and a local patch. The patch preserves the input domains, public examples and machine code. It adds conditions on component boundaries, the final qualifying dot, the directory prefix and exact two-dot components. The loop invariants now carry these facts through the scan.

| Routine | Flagged before | Flagged after | Previously accepted wrong answers now rejected |
|---|---:|---:|---:|
| `ext_off` | 5/10 | 0/10 | 5 |
| `dirname_len` | 9/10 | 0/10 | 38 |
| `basename_off` | 6/10 | 0/10 | 10 |
| `has_dotdot` | 10/11 | 0/11 | 10 |

All four original routines proved against both versions with Zero 0.19.0 and Z3 5.4.1. Both runs used byte-identical probes. Of 206 proposed outputs, only the 41 published answers satisfied the revised specs. Zero 0.18.2 also proved the revised versions. The pinned study above continues to exercise the original, weaker specs.

## ZilchJS page count

The [Wasm helper](https://github.com/richardanaya/zilchjs/blob/8e3ab4fde7c786c30a4628e2ce6f727b388526e5/scripts/engine/leaves_pure.py#L92-L96) computes the number of 65,536-byte pages needed for a byte count. Its [unrestricted u32 spec](https://github.com/richardanaya/zilchjs/blob/8e3ab4fde7c786c30a4628e2ce6f727b388526e5/specs/leaf_pages_for_bytes.spec.json) uses the same fixed-width addition and shift as the [12-byte body](https://github.com/richardanaya/zilchjs/blob/8e3ab4fde7c786c30a4628e2ce6f727b388526e5/src/wasm32/leaf_pages_for_bytes.hex). Both wrap before shifting. We packaged that body as a single function using the [project's module layout](https://github.com/richardanaya/zilchjs/blob/8e3ab4fde7c786c30a4628e2ce6f727b388526e5/scripts/verify-leaves.py#L51-L67) and compared the fresh proof's spec digest with its [manifest](https://github.com/richardanaya/zilchjs/blob/8e3ab4fde7c786c30a4628e2ce6f727b388526e5/manifest.json#L283-L289).

| Bytes | Mathematical ceiling | Executed Wasm |
|---:|---:|---:|
| 4,294,901,760 | 65,535 | 65,535 |
| 4,294,901,761 | 65,536 | 0 |
| 4,294,967,295 | 65,536 | 0 |

The checker recognized the ceiling-division pattern and derived the first carry without an input fixture. Zero accepted 0 and rejected 65,536 at that input. [Separate execution](pages.mjs) checked the preceding value and every one of the final 65,535 u32 values. All 65,535 returned zero.

**Scope matters.** The [observed caller](https://github.com/richardanaya/zilchjs/blob/8e3ab4fde7c786c30a4628e2ce6f727b388526e5/scripts/engine/runtime.py#L886-L901) compares the requested end against the current size as signed i32 before computing a positive delta. Its documented 8 MiB limit is far below this boundary. This is a missing domain assumption if the helper promises mathematical rounding, with no established application failure. A narrower contract could bound the delta at 4,294,901,760, or a full-domain implementation could use quotient plus a nonzero-remainder indicator.

The same project's [ASCII digit predicate](https://github.com/richardanaya/zilchjs/blob/8e3ab4fde7c786c30a4628e2ce6f727b388526e5/scripts/engine/leaves_pure.py#L18-L23) proved. All 256 byte inputs matched the documented range, and no sampled alternative passed.

## Reality Lab controls

Both published [pixel-rounding implementations](https://github.com/kvnloo/reality-lab/tree/e51194e9137f10033b1d0b75af396cb59188a515/experiments/pixel-rounding) used the same spec. The multiply version proved and distinguished all [three examples](https://github.com/kvnloo/reality-lab/blob/e51194e9137f10033b1d0b75af396cb59188a515/test-coverage.mjs#L75-L91) from sampled alternatives. The three-shift version was already known to fail. Zero refuted it and the extension stopped before reviewing its spec. We excluded it from the discoveries.

## What remains uncertain

This bounded check cannot establish that a contract completely expresses human intent. It can show that an approved example and a conflicting answer are simultaneously legal. It also surfaces an arithmetic hypothesis for human review. Nothing here indicates an unsound solver, a new upstream report, or a project-wide defect rate.

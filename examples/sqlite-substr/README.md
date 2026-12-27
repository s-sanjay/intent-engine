# The SQLite rewrite that passed 1,445 checks and still crashed

Put a Unicode line separator (U+2028) between `A` and `B`. Ask for the second character. SQLite returns that character. Our first JavaScript port exited without returning a result.

The substring math was right. Node’s `readline` split a valid JSON string in two before `JSON.parse` could read it. Writing the same character as the six ASCII characters `\u2028` hid the bug. The same thing happened with U+2029.

## Reproduce the failure

From the repository root, use Python 3.11+ and Node.js. We used Python 3.12.14, SQLite 3.53.1 and Node 24.22.3.

```sh
d=examples/sqlite-substr
python3 -m intent compare "$d/intent.toml" -- node "$d/first.cjs"
python3 -m intent compare "$d/separators.toml" -- node "$d/first.cjs"
```

The first command matches 1,445/1,445. On the Node version above, the second exits with status 2 because the adapter crashes. The [two-case regression](separators.toml) sends literal UTF-8. The [fix](candidate.cjs) breaks records only at LF and retains partial records between chunks. The [original substring function](first.cjs) stayed the same.

```sh
python3 -m intent compare "$d/separators.toml" -- python3 "$d/original.py"
python3 -m intent compare "$d/separators.toml" -- node "$d/candidate.cjs"
python3 -m intent compare "$d/intent.toml" -- python3 "$d/original.py"
python3 -m intent compare "$d/intent.toml" -- node "$d/candidate.cjs"
python3 -m intent challenge "$d/intent.toml" --strict
```

## What did Intent contribute?

The existing [length contract](../../contracts/sqlite/substring/intent.toml) answers a narrower question. Both `ab` and `ba` have length two. This rewrite needs the exact characters in order.

We asked Codex to port one real SQL function using [SQLite as the reference](original.py). A fresh Codex profile installed Intent v0.4.0 from GitHub and discovered all four skills. A separate CLI login failed before the model turn, so we gave independent Codex agents the installed rewrite and review skill files directly. This exercised the workflows and the published CLI. Automatic invocation in a signed-in session remains untested.

```text
$intent:rewrite Port SQLite’s three-argument substr(text, start, length)
to JavaScript for use without a database. Preserve the exact returned
text. Use non-null Unicode scalar strings and integer start and length
between -10000 and 10000. Use SELECT substr(?, ?, ?) as the reference.
Keep the first running port and show any discrepancies before fixing them.
```

1. **Clarify the rule.** For `substr('abc', 0, 3)`, SQLite returns `ab`. Clamping the start to one first would give `abc`. A negative length selects preceding characters in their original order.
2. **Challenge the examples.** Seven rule mutations survived 30 examples. One changed how position zero was handled. Five more answers from SQLite [caught all seven](../../tests/test_sqlite_substr.py). The final [contract](intent.toml) caught 71 changes. Another 18 were equivalent on this domain.
3. **Keep the rule fixed.** SQLite, the first port and the corrected port each matched the same 1,445 cases. The domain is five strings × 17 starts × 17 lengths. The contract records exact results for those strings because the expression language cannot slice arbitrary text.
4. **Go outside the contract.** The rewrite agent’s broader test and a separate read-only review both found the line separator crash. We then added the two-case regression. A second port written without Intent independently hit and fixed the same issue. This run gives us a repeatable check, with no evidence that the plugin outperformed the other agent.

The contract digest for all three runs was `f2ee26d334c24296e3df11ad7166f93b081b49e455a9cf102325a127b85073a5`. Use `python3 -m intent show examples/sqlite-substr/intent.toml` to inspect the rule, examples and digest.

## Verify the fix independently

```sh
python3 "$d/verify.py"
python3 "$d/check.py" "$d/candidate.cjs"
python3 "$d/check.py" "$d/candidate.cjs" --escaped
```

| Test | Result after the fix |
|---|---:|
| [Author’s tests](verify.py) including signed boundaries, long strings and seeded random cases | 64,323/64,323 |
| [Independent cases](check.py) sent as raw UTF-8 | 16,824/16,824 |
| The same independent cases sent with JSON escapes | 16,824/16,824 |

The independent cases were designed without seeing the contract or port. The first run used escaped text and passed even on the first port. After the bug surfaced, we replayed the same inputs as raw UTF-8. We repeated the raw check on SQLite 3.46.1 with the same result. Counts overlap and should be read separately.

**Limits.** We found no differences in the substring calculation itself. We tested valid Unicode scalar strings, including embedded NUL, and signed integer arguments. The port follows the observed behavior of these SQLite builds up to the first NUL. SQL NULL, BLOBs, coercions, an omitted length and other build settings are outside this experiment. The contract is pending human review. No part of this JavaScript port has a machine-code proof.

[See what a formal proof can miss](../../adapters/zerolang/README.md#can-a-wrong-decoder-pass-a-proof) · [Back to Intent](../../README.md)

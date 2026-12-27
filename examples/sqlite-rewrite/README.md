# Does Intent beat a good prompt?

**Both final ports passed. Both approaches caught the later regression.** The extra artifact Intent gave us was a small rule we could review and run without keeping the old implementation alive.

## Start with the later change

Run this from the repository root with Git, Python 3.12 and Node.js 24. No model or database server is needed. The optional fuzzer uses Python’s built-in SQLite library.

```sh
python3 examples/sqlite-rewrite/replay.py --with-fuzzer
```

The [replay](replay.py) creates a disposable Git repository. The checker and the [expected digest](pin.txt) live outside the proposed changes. A local review record in the temporary repository is explicitly synthetic. No one is recorded as approving a contract.

We introduced this change deliberately in the [actual port](guided/candidate.cjs).

```diff
- const anchor = start < 0 ? chars.length + start : start - 1;
+ const anchor = start < 0 ? chars.length + start : Math.max(1, start) - 1;
```

That looks like a reasonable way to enforce one-based indexing. SQLite spends one position before the first character when the start is zero.

| Proposed commit | Branch’s own review check | Independently pinned check | Accepted branch |
|---|---|---|---|
| Working port | Pass | 12/12 match | Advances |
| Clamp zero to one | Pass | 3 differences | Unchanged |
| Keep the bug and replace the rule, examples, local pin and local approval | Pass | Digest differs, program never starts | Unchanged |
| Restore SQLite behavior | Pass | 12/12 match | Advances |

The prompt-only fuzzer also found **103 differences in 24,655 cases** when run on the same changed file with the old program available. The replay uses its original inputs and comparator, skipping minimization and saving to keep the run fast and read-only. Omit `--with-fuzzer` to run the pinned check without the original program.

### What did we pin?

The [12-case rule](intent.toml) is separate from the larger draft written by the agent. It checks the exact text returned for `substr('abc', start, length)`. We chose this boundary and queried SQLite before introducing the regression.

| Start | Length 1 | Length 2 | Length 3 | Length 4 |
|---:|---|---|---|---|
| −1 | `c` | `c` | `c` | `c` |
| 0 | `""` | `a` | `ab` | `abc` |
| 1 | `a` | `ab` | `abc` | `abc` |

From the repository root, compare the two readings. The first command should exit 1 and show the three differences. The second checks the reference, port and contract together.

```sh
d=examples/sqlite-rewrite
python3 -m intent clarify "$d/intent.toml" "$d/clamp.toml"
python3 -m intent verify "$d/intent.toml" --old "python3 $d/original.py" --new "node $d/guided/candidate.cjs"
```

The [GitHub Actions job](../../.github/workflows/rewrite.yml) runs on pushes and pull requests. It takes the checker and expected digest from a fixed Git revision and reads the proposed rule and implementation from a second checkout. The final step runs the new program alone. The separate replay step also runs the saved fuzzer using SQLite.

**Enforcement depends on who controls the check.** The replay really withholds two Git branch updates. It runs only our known example programs. It does not configure GitHub branch protection or isolate arbitrary code. A person who can replace the trusted workflow, checker or pin can change the policy. A program can also be written specifically to pass a finite set of tests. [Set up independent enforcement](../../docs/contracts.md#keep-a-decision-across-changes).

## Same model, same task

Two fresh Codex agents inherited the same model with no model override, worked in separate directories and had the same [task and limits](task.txt) and [Python reference](original.py). Both used the proposed fuzzing prompt. We gave the second agent the additional rewrite skill and CLI from [revision a4b7827](https://github.com/s-sanjay/intent-engine/tree/a4b7827240eb64df0147df50c6b3a79da76fcdd5/.agents). It read the skill files directly. This was one paired trial, without a separate model for specification generation.

| | [Prompt alone](prompt/prompt.txt) | [Same prompt plus Intent](guided/prompt.txt) |
|---|---|---|
| First executable attempt | [Crashed](prompt/first.cjs) on literal Unicode line separators | [Passed](guided/candidate.cjs) all 9,637 cases |
| Final attempt | [9,637/9,637](prompt/candidate.cjs) | [9,637/9,637](guided/candidate.cjs) |
| Author’s own differential tests | [24,655 cases](prompt/fuzz.py) | [37,081 cases](guided/fuzz.py) |
| Saved evidence | [Five regression inputs](prompt/regressions.jsonl) | [900-case draft](guided/intent.toml), 16 examples, 29 rule mutations caught |

The [skill guide](https://github.com/s-sanjay/intent-engine/blob/a4b7827240eb64df0147df50c6b3a79da76fcdd5/.agents/references/engine.md) already warned about U+2028 and U+2029 after an earlier experiment. The prompt-only agent discovered the same bug through fuzzing and fixed it by reading only LF as a record boundary. The guided agent’s first and final programs were identical. The first-pass difference cannot establish a general advantage.

A third agent independently prepared [the test set](judge.py) without seeing either implementation. It ran the real SQLite query through Python and compared decoded JSON objects. Of 9,637 distinct input records, 9,565 returned text and 72 returned validation errors. Our Python wrapper defines these errors. The contract checker treats an adapter error as a failed run, so the independent checker and fuzzers handle the error comparisons.

### Repeat the tests

```sh
cd examples/sqlite-rewrite
python3 judge.py prompt/candidate.cjs guided/candidate.cjs
python3 judge.py prompt/first.cjs
```

The last command reproduces the initial execution error on Node 24.22.3 and should exit 2. A failed batch has no accuracy score. The test uses seed 314159. With Python 3.12.14 and SQLite 3.53.1 the input SHA-256 was `ed49d08f07486d1f02b7d39a9de64eb66f1301510a09424f3755c384f740cfe3`.

To repeat the author tests from that directory, run the commands below. The saved scripts share one copy of the reference. Each fuzzer can append new failures to a local regression file.

```sh
(cd prompt && python3 fuzz.py)
(cd guided && python3 fuzz.py && python3 edges.py)
python3 ../../bin/intent verify guided/intent.toml --old "python3 original.py" --new "node guided/candidate.cjs"
```

Inputs are Unicode scalar strings and signed integer positions and lengths in −10,000 through 10,000. The programs also handle the invalid values listed in the task. We did not exhaust every input sequence or test arbitrary SQL, malformed JSON or duplicate keys. Counts from different suites overlap. No machine-code proof or timing claim applies to these ports.

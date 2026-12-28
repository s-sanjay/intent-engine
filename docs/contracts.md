# Contract reference

A contract describes one deterministic output over a bounded set of named inputs. Put an `intent.toml` in any nested folder under the current directory's `contracts/`. Use `intent list` to discover IDs. Most commands accept an exact ID, a project prefix such as `sqlite`, a directory, or a file path. For single-contract commands, use a full ID. A project prefix selects its top-level intent.toml if present, otherwise it needs an unambiguous match.

## Try a rule without a file

```sh
intent challenge --rule 'x >= 50' --no 49 --yes 51
intent challenge --rule 'x >= 50' --no 49 --yes 50 51 --strict
```

Use `x` for one integer input. Supply at least two different inputs under `--yes` (expected true) or `--no` (expected false). Intent checks the inclusive range between the smallest and largest examples, up to 100,000 integers. In the first command both `x >= 50` and `x > 50` fit the examples. The second command adds the case that tells them apart.

A mismatch with an expected answer fails the check. A change that escapes your examples is a warning, or a failure with `--strict`. A pass only covers the rule edits and range tested. For more inputs, explicit ranges or saved reviews, use a contract file.

## A complete contract

```toml
schema = 1
id = "store.free-shipping"
title = "Determine free shipping"
intent = "Orders of at least 50 units ship free."
source = "Delivery policy, edition 3, paragraph 6"
scope = "Whole units after discounts, excluding tax. No special regions."
questions = []

[domain]
subtotal = { min = 0, max = 100 }

[[rules]]
id = "F1"
description = "The threshold includes exactly 50."
when = "subtotal >= 50"
expect = "True"

[[rules]]
id = "F2"
description = "Lower amounts require a fee."
when = "otherwise"
expect = "False"

[[examples]]
name = "below the threshold"
input = { subtotal = 49 }
expected = false

[[examples]]
name = "exactly the threshold"
input = { subtotal = 50 }
expected = true
```

Each rule ID is unique within the contract. Each example needs a unique name, a distinct input point in the domain and an expected TOML scalar. The last rule may use `otherwise` for all remaining inputs. All other predicates must be disjoint. Gaps, overlaps, unreachable rules, invalid expressions, incorrect examples and inconsistent output types fail checking. A named question or a reachable rule without a passing example triggers a warning. Resolving a question means recording the chosen interpretation and evidence, then removing the question.

**Try weakening the examples.** Replace the subtotal of 50 with 51. The examples still pass. Run `intent challenge`. A mutation to `subtotal > 50` survives. Intent gives the distinguishing input 50 and both outcomes. Check the actual policy before accepting a new example.

## Expressions and limits

- A domain has 1–16 inputs. Use an inclusive integer range or a nonempty array of unique values of one type. The Cartesian product is limited to 100,000 combinations. Reduce broad domains to meaningful partitions and label the exclusions.
- Expression syntax follows a restricted Python grammar. Use integers, quoted strings, `True`, `False`, input names, parentheses, `+ - * // %`, integer bitwise operations `& | ^ << >>`, comparisons, `and or not` and conditional expressions. `//` floors toward negative infinity. `%` has the divisor's sign. See the PostgreSQL example for a different remainder rule.
- Integer operations stay in [−2⁶³, 2⁶⁴−1] with errors on overflow. Shift counts range from 0 to 63. Strings have a limit of 1,024 characters. Boolean conditions are strict. There are no calls, attribute access, arbitrary Python execution or automatic string conversions.
- `expect` contains an expression as text, such as `"True"`. An example's `expected` contains a literal, such as `true`. String outputs need quotes inside the expression, for example `expect = "'ok'"`.
- Report HTML displays integers beyond JavaScript's safe range as decimal strings to preserve the digits. JSON and JSON Lines carry the original integer. Use an exact integer parser for large values.
- Mutation tests change individual comparisons, swap arithmetic operators, or perturb a rule output. A surviving change gets one counterexample unless all declared inputs produce identical results. A gap, conflict or invalid calculation also distinguishes a change. These edits are a limited test of the examples. They cannot identify every missing requirement.

## Compare a rewrite

```sh
intent verify intent.toml --old "python3 original.py" --new "node candidate.cjs"
```

Both programs receive the same JSON Lines batch in the same order. Intent checks old against new, old against the rule and new against the rule. If both programs make the same mistake the check still fails. A mismatch prints up to five inputs, the expected and actual values and replay commands. Use `--json` to get separate mismatch counts. The sample follows enumeration order. Use a fuzzer for shrinking failures beyond the declared cases.

Each quoted command uses POSIX argument splitting. Shell expansion, pipes and redirection are disabled. The [adapter protocol](#compare-a-program) and timeout apply to each child separately. An error response or process failure stops verification. To compare expected application errors with a contract, map them to explicit scalar values in both adapters. The [SQLite experiment](../examples/sqlite-rewrite/README.md) also checks complete error objects independently.

### Keep a decision across changes

After reviewing the rule and its witnesses, take the full digest from `intent show`. An authorized reviewer can record a local decision with `intent approve`. Store the reviewed digest independently in a protected CI policy. Supply it with `--pin` on every run. After the original program retires the pinned rule still works on its own.

```sh
intent verify intent.toml --pin "${REVIEWED_DIGEST:?missing review digest}" --new "node candidate.cjs"
```

A different contract stops the run before either adapter starts. A missing or malformed digest fails this command. A matching digest binds the parsed contract, including intent, examples and domain. It cannot identify the reviewer. A matching pin still blocks unresolved questions and rules without witnesses. Run `challenge --strict` before recording any approval. Without a pin, `verify` requires both programs and reports outstanding warnings.

Keep the checker, workflow, reference, adapter selection and digest outside the proposed edit. Require the job to pass before merging, restrict direct writes, and require independent review of the policy itself. Isolate candidate code from privileged services and credentials. A command running in a writable checkout cannot enforce these permissions. [See a working example and its limits](../examples/sqlite-rewrite/README.md).

## Clarify two interpretations

```sh
intent clarify first.toml second.toml
```

Write two readings over the same named inputs, independently when possible. Intent checks examples, mutates both drafts, and compares the resulting mappings. It prints disagreements and changes in coverage. Invalid rules need fixing before comparison. A disagreement, failed check or surviving mutation exits 1. A clean result establishes agreement only on the shared finite domain. The command never calls a model or chooses an interpretation for the owner.

## Compare a program

```sh
intent compare kafka.key-partition --timeout 30 -- python3 adapters/rewrites.py kafka
intent compare sqlite.page-size --json -- node adapters/sqlite.mjs
```

Everything after the separator goes directly to one child process without a shell. Protocol is UTF-8 JSON Lines in input enumeration order, one result per request. Read until EOF, with no header. Send logs to stderr. Respond with `{"output":42}` or terminate the comparison with `{"error":"reason"}`. To test an expected product error, encode that outcome as part of the contract, for example a string status. A transport error stops the run.

The child runs in the current directory with your environment and permissions. The runner buffers the batch in memory and times out after 15 seconds by default. Use trusted, bounded programs and fixtures. The core contract never launches a program by itself. Elapsed adapter time includes transport and startup, so use a separate benchmark for throughput.

To replay a string with a NUL or a line break, use the complete JSON object printed by `compare`. A shell cannot put a literal NUL inside an argument. In a source checkout, try the [SQLite example](../examples/sqlite-substr/README.md).

```sh
python3 -m intent explain examples/sqlite-substr/intent.toml --input-json '{"text":"a漢🙂\u0000z","start":-1,"length":1}'
```

The result is `🙂`. This input contains a NUL before `z`. Use either `--input-json` or `name=value` pairs. Ordinary string values in pairs are literal, so a backslash followed by `u0000` stays six characters.

## Review and automation

| Command | Purpose |
|---|---|
| `intent verify ID --old "OLD" --new "NEW"` | Compare both programs and the rule on the same inputs |
| `intent clarify a.toml b.toml` | Challenge both readings and show the inputs where they disagree |
| `intent check --json` | Validate all contracts and emit structured evidence |
| `intent challenge --strict --html report.html` | Test examples against mutations and fail on warnings |
| `intent show ID` | Read rules, scope, examples, source and full digest |
| `intent explain ID arg=value` | Evaluate one point and identify the rule |
| `intent export ID --format contract` | Emit machine-readable JSON, including expression strings |
| `intent export ID` | Stream labeled input and expected-output vectors as JSON Lines |
| `intent diff old.toml new.toml` | Compare typed domains and outputs, reporting added, removed and changed cases |
| `intent approve ID --reviewer NAME --digest DIGEST` | Write a local review record after successful checks and mutation tests |
| `intent challenge --strict --require-approval` | Reject unreviewed changes as well as failed checks |

Review the source, scope, assumptions, examples and unexpected alternatives before supplying your name and the full digest from `show`. An approval creates a sibling `intent.approval.json`. The digest covers all parsed contract data, including prose and examples. TOML comments and formatting are excluded. A changed digest blocks normal checks until the new meaning has been reviewed. A removed record returns to pending, so use `--require-approval` for release checks. A local record is editable, with no identity authentication. Use repository reviews for accountability.

A contract approval records a decision about the specification. Rerun external adapters and any formal proof for the implementation under review. A behavioral diff can agree even if the intent or reference changed. The diff command deliberately compares mappings independent of example correctness. Run `check` on both sides too.

**Exit codes** are 0 for success, 1 for failed checks, mismatches or a behavioral difference, and 2 for invalid input, usage or adapter failure. A warning alone is nonblocking unless you use `--strict`. Pending approval is allowed unless you request `--require-approval`. Use `--json` with commands that support it for scripts. Reports may contain example data, source locations and review names. Treat them as project files.

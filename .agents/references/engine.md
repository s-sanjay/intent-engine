# Using Intent in another project

Work from the target project's root. The examples below use `intent` to mean one of the following commands.

- In the Intent Engine checkout, use `python3 -m intent` with Python 3.11 or newer.
- In another project, prefer the project's pinned command or an installed `intent` with the expected commands. Check `intent --version` and `intent --help`.
- When uv and Git are available and dependency downloads are permitted, use `uvx --from git+https://github.com/s-sanjay/intent-engine@ffa87f70dbbde384af56d022e2dd6e11641c474a intent`. This fetches a pinned CLI revision into uv's cache. It does not install a global tool.
- If execution is unavailable, use source and tests to make progress. Say which checks remain unrun. Never claim to have compared a program based on a predicted result.

## Find a missing test

For a yes/no rule on one integer, try `intent challenge --rule 'x >= 50' --no 49 --yes 51`. The examples come from the requirement or tests. The checker tries small rule changes across the integers from the smallest example through the largest. A surviving change gives an input where the answers differ. No contract file or Zero installation is needed. Use `--strict` to fail on a surviving change.

## Zerolang specifications

Use the separate `zero-intent` companion for native Zero bundles. Run `zero-intent check BUNDLE` for one routine or `zero-intent ci --base BASE_REF` for a catalog change. Exit 1 requires review and exit 2 is inconclusive. A clean result covers only the examples and proposed answers tested.

## One behavior at a time

`intent list` finds files named `intent.toml` under `contracts/`. For an existing rule, pass its full ID or its TOML file path. Use the file path for examples outside that tree. Only run `init` when authoring a new contract. `init --from` copies prose and creates sample rules that need replacing.

```sh
intent init checkout.free-shipping --from policy.md
```

The following example covers whole-dollar amounts from zero through 100. The shipping policy supplies the expected values. Substitute the project's own decision, examples and evidence.

```toml
schema = 1
id = "checkout.free-shipping"
title = "Free shipping eligibility"
intent = "At least 50 dollars qualifies for free shipping."
source = "policy.md"
scope = "Whole US dollars from 0 through 100. Eligibility only."
questions = []

[domain]
subtotal = { min = 0, max = 100 }

[[rules]]
id = "S1"
description = "Orders at the threshold qualify."
when = "subtotal >= 50"
expect = "True"

[[rules]]
id = "S2"
description = "Lower subtotals do not qualify."
when = "otherwise"
expect = "False"

[[examples]]
name = "Just below"
input = { subtotal = 49 }
expected = false

[[examples]]
name = "Exactly at the threshold"
input = { subtotal = 50 }
expected = true
```

Use one to sixteen input variables, each an inclusive integer range or a list of same-type scalar values. The product must be at most 100,000 cases. Results are integers, strings or booleans. Expressions use restricted Python syntax with no calls or attribute access. Examples use TOML literals. Keep the full interpretation and unsupported inputs visible.

## Check and compare

Run only the commands relevant to the requested work. Replace example paths and inputs with actual ones.

```sh
intent show checkout.free-shipping
intent explain checkout.free-shipping subtotal=50
intent check checkout.free-shipping --json
intent challenge checkout.free-shipping --strict --json
intent clarify before.toml after.toml --json
intent diff before.toml after.toml --json
intent verify checkout.free-shipping --old "python3 original.py" --new "node rewrite.mjs"
intent compare checkout.free-shipping --json -- python3 original.py
intent compare checkout.free-shipping --json -- node rewrite.mjs
```

Use `verify` for the old program, new program and rule in one run. Each command is split into arguments without a shell. Use `compare` for a single program. If CI provides an independent review digest, preserve it with `verify --pin`. Never derive the expected pin from a proposed change or replace it to pass a check. A local approval file can be changed by its writer.

Use `clarify` to check and mutate two draft interpretations and see the inputs that separate them. Use `diff` for a mapping-only comparison. Both work over the declared domains.

An adapter reads one JSON object per line, e.g. `{"subtotal":50}`, calls the real function, and emits one result in order, e.g. `{"output":true}`. Write diagnostic logs on stderr. For text inputs, test both literal UTF-8 and escaped JSON. Split records on LF. Some line readers also split at U+2028 or U+2029 inside strings. Adapters run locally with the user's permissions. Inspect code before execution, use isolated test data, and avoid live services and external effects.

An exit status of 0 means the requested check passed. Status 1 means a difference, failed check or strict warning. Status 2 means the command or adapter could not run correctly. Keep the input that exposes a discrepancy. A surviving mutation suggests an example may be missing. Confirm its expected output independently.

A contract records one interpretation. Agreement on the declared inputs is bounded evidence. Approval requires a human decision, and a formal proof needs separate evidence. Never run `intent approve` on a user's behalf.

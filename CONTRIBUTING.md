# Contribute to Intent

Start with one behavior that would be easy to change by accident. A short, independent example is enough for a first contribution. You only need Python 3.11 or later to run the core checks.

## First five minutes

1. Fork the repository and clone your fork. Create a branch for one change.
2. To trace one concrete decision, try the [shipping exercise](examples/shipping/README.md) or use the [four Codex prompts](docs/codex.md).
3. Run `python3 -m intent explain tantivy.whitespace separator=160`. Check the argument against the [pinned source](https://github.com/quickwit-oss/tantivy/blob/0.22.0/src/tokenizer/whitespace_tokenizer.rs#L33).
4. Compare `python3 -m intent compare tantivy.whitespace -- python3 examples/whitespace.py --naive` with the same command without `--naive`. The first exits with 1 and the second exits with 0.
5. Pick a task below. If a proposed change affects the file format or CLI, open a design issue first. A small correction can go directly to a pull request.

## Good first contributions

- **Show a boundary.** Add U+202F, the narrow no-break space, to the domain and examples of `tantivy.whitespace`. Check its expected output with the upstream filter. Explain how the naive port treats it.
- **Write a second implementation.** Port `sqlite.page-size` to Go, Rust or another language via JSON Lines. Include one command to run it and a deliberate failing case in the tests.
- **Check a source.** Review the treatment of empty lists in `sqlite.not-in` against the linked SQLite truth table. Explain any disagreement using a short SELECT query.
- **Improve diagnostics.** Add an example of confusing output to an issue. Include the contract, exact command, observed output and suggested improvement. Remove private inputs first.

## Add a contract

Use `python3 -m intent init project.operation` from the repository root. Replace the starter text, domain, rules and examples. A contract needs a source or explicit local decision, a clear exclusion list, and independently chosen examples for every reachable rule. Remove resolved questions. Keep the input domain small enough to enumerate. [Contract syntax](docs/contracts.md) and [the rewrite guide](docs/rewrites.md) cover the details.

Keep executable adapters separate from contracts. Avoid dependencies in the core library. Place optional reference integrations in `adapters/upstream` and pin the tested version. State how to install and run them in an isolated environment. A single-contract adapter reads flat JSON Lines and returns one scalar result per input. Keep any batching specific to the demo runner.

## Before submitting

```sh
python3 -m unittest discover -v
python3 -m intent challenge --strict
python3 demo.py
```

Check one affected integration using [the reference instructions](docs/upstream.md). Describe which versions and inputs you tested and what remains outside the check. The example report in docs is a release snapshot. Leave it unchanged in routine contributions.

Use a focused branch and explain the change in the pull request. Include a regression example for a behavioral change. Keep generated binaries, dependencies, local approvals and personal information out of submissions. No contributor license agreement is required. Submit only work you have the right to contribute under [Apache-2.0](LICENSE).

## How review works

Anyone may propose a change. Maintainers review contracts against sources, run independent witnesses where possible, and decide merges. Schema changes should include a migration example and a versioning plan. A local approval file records a reviewer decision about one digest. Repository maintainers handle formal review of shared contracts. Do not approve examples on someone else's behalf.

## Edit the Codex plugin

The [plugin manifest](.agents/.codex-plugin/plugin.json) points to four [skills](.agents/skills). The repository marketplace and the checkout share the same files. Keep each skill focused on a single outcome and preserve read-only behavior for explanation and review requests. Changes to commands should update the [shared reference](.agents/references/engine.md) and [worked prompts](docs/codex.md). Use `python3 -m unittest tests.test_codex` to check the plugin layout and local installation. The installation test uses a temporary profile and requires a Codex CLI with plugin support.

## Reproduce the downloads

Use a clean checkout of a release tag with Python 3.12, Git and pip. The package script uses the committed Git tree for the source archive. It embeds the captured comparisons and the offline report in a single HTML file.

```sh
python3 tools.py
python3 -m pip wheel --no-deps -w dist .
python3 scripts/package_preview.py
cd dist
sha256sum --check SHA256SUMS.txt
```

The [release workflow](.github/workflows/release.yml) builds and tests the downloads with read-only permissions. Only the separate upload job can write to the release. Pull requests never trigger that workflow.

## Community expectations

Be respectful, critique the evidence rather than the contributor, and avoid harassment or personal attacks. Maintainers can moderate disruptive participation. For sensitive issues, use the [private reporting guidance](SECURITY.md).

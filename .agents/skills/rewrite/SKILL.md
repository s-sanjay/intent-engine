---
name: rewrite
description: Port, replace or refactor code while preserving an observable behavior. Use Intent to compare a trusted original and a candidate implementation against the same executable rule and report differences.
---

# Rewrite code

1. Identify the old entry point, requested target and caller-visible behavior. Read the existing rule and its examples. For a missing rule, follow the [encoding workflow](../encode/SKILL.md) within the requested scope. Separate intentional differences from accidental regressions.
2. Follow the [engine guide](../../references/engine.md). Check the contract and run the original through a trusted adapter first. Record the digest, domain, version and match count. A baseline disagreement is a finding. Investigate before treating it as the behavior to preserve.
3. Implement the requested change in the target language. Use separate thin adapters for the two implementations. Keep inputs, units, expected results and the contract digest fixed for both comparisons. Avoid translating the contract expression into a substitute for the actual reference.
4. Use `intent verify RULE --old "REFERENCE" --new "CANDIDATE"` to compare both programs and the rule on identical inputs. Keep a supplied external pin fixed. If an older CLI lacks `verify`, use separate `compare` calls and label any missing checks. When it disagrees, reproduce one input on both sides and trace the responsible line. Fix the candidate when the requested behavior is clear. Add a regression case and rerun both comparisons and the project's relevant tests. Keep the rule intact unless the user explicitly wants a requirement change.
5. If the contract omits valid inputs and a trusted reference is available, test a few of those inputs directly against it. Compare the full result through the adapter. Report these checks separately. Add a regression test for any new failure without changing the original rule.
6. Return the implementation changes, match totals for each side, one example that would break an incorrect port, and exclusions. Distinguish any comparison you could not run. Do not claim full equivalence outside the domain.

If the request is for a plan, give the steps and evidence needed without editing code.

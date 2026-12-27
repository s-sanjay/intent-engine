# Would the rewrite charge shipping on a $50 order?

The [policy](policy.md) says **$50 ships free**. A one-character mistake in a JavaScript port changes the answer for exactly one subtotal. Try it from the repository root with Python 3.11+ and Node.js.

## Understand the original

[Python](original.py) checks `subtotal >= 50`. A $49 order pays for shipping. A $50 order qualifies.

## Encode the policy

The [contract](intent.toml) records the policy as two rules and three examples. Ask which rule covers $50, then check whether the examples catch changes to the rules.

```sh
python3 -m intent explain examples/shipping/intent.toml subtotal=50
python3 -m intent challenge examples/shipping/intent.toml --strict
```

Rule `S1` returns `true`. The examples catch all three changes Intent tries. The $50 example catches a switch from `>=` to `>`.

## Find a missing example

Suppose you tested only $49 and $51. Could you tell which rule the author meant?

| Subtotal | Original rule `>= 50` | Alternative `> 50` |
|---|---|---|
| $49 | Pays shipping | Pays shipping |
| **$50** | **Ships free** | **Pays shipping** |
| $51 | Ships free | Ships free |

Try **mutation testing**. Copy [intent.toml](intent.toml) to `scratch.toml` in the repository root. In the copy, remove the entire `[[examples]]` block named `Exactly at the threshold`. Keep $50 in the input range.

```sh
python3 -m intent check scratch.toml --strict
python3 -m intent challenge scratch.toml --strict
```

The first command passes. Every subtotal has one answer, and both remaining examples match. The second command deliberately fails. Intent changes one part of the rule in memory and tests the examples again. When both still pass, it searches the declared range for a **counterexample**.

```text
2 changes caught   0 equivalent   1 survived
S1  when = subtotal > 50   {"subtotal":50} → true vs false
```

Intent found the question to ask. **Does exactly $50 qualify?** The [policy](policy.md) says yes. That independent answer is what makes $50 a useful regression test. Restore the example and all three changes are caught.

If the range excluded $50, both rules would agree on every declared input. Intent would classify this change as equivalent within that range. Choosing the inputs matters as much as choosing the examples.

## Check the rewrite

Compare both implementations with the same contract. The second command deliberately exits with code 1.

```sh
python3 -m intent compare examples/shipping/intent.toml -- python3 examples/shipping/original.py
python3 -m intent compare examples/shipping/intent.toml -- node examples/shipping/rewrite.mjs --broken
```

Python matches **101/101**. The [JavaScript port](rewrite.mjs) with `--broken` matches **100/101**. Its `>` check would charge shipping on a $50 order.

```text
S1   {"subtotal":50}   expected true, got false
```

Run the corrected version with `>=`.

```sh
python3 -m intent compare examples/shipping/intent.toml -- node examples/shipping/rewrite.mjs
```

**101/101 match.** This covers free shipping eligibility for every whole-dollar subtotal from $0 through $100. Amounts in cents and the shipping fee itself are outside this check.

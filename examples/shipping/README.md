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

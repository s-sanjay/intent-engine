# Four separators that change an index

Porting Tantivy's whitespace tokenizer to Python looks like a one-liner. Try it on a nonbreaking space between A and B.

```python
text = "A\u00a0B"
print(text.split())   # ['A', 'B']
```

The [Tantivy 0.22.0 implementation](https://github.com/quickwit-oss/tantivy/blob/0.22.0/src/tokenizer/whitespace_tokenizer.rs#L33) uses Rust's [is_ascii_whitespace](https://doc.rust-lang.org/std/primitive.char.html#method.is_ascii_whitespace) predicate. [Python's default split](https://docs.python.org/3/library/stdtypes.html#str.split) recognizes additional whitespace. Tantivy returns a single token for this input. If you port only the query side of a search application, you can end up asking for different terms than the ones the index contains.

## Reproduce in under a minute

```sh
python3 -m intent compare tantivy.whitespace -- python3 examples/whitespace.py --naive
python3 -m intent explain tantivy.whitespace separator=160
python3 -m intent compare tantivy.whitespace -- python3 examples/whitespace.py
```

We put each of twelve separator code points between A and B. The naive port differed on four.

| Decimal | Character | Python split | Tantivy 0.22.0 | Compatible port |
|---:|---|---:|---:|---:|
| 11 | U+000B vertical tab | 2 | 1 | 1 |
| 160 | U+00A0 no-break space | 2 | 1 | 1 |
| 8195 | U+2003 em space | 2 | 1 | 1 |
| 12288 | U+3000 ideographic space | 2 | 1 | 1 |

The [corrected implementation](../examples/whitespace.py) counts transitions into words, recognizing only horizontal tab, line feed, form feed, carriage return and ordinary space as separators. It matches all twelve inputs. To run the library itself with the [optional setup](upstream.md), use the following command.

```sh
python3 -m intent compare tantivy.whitespace -- .venv/bin/python adapters/upstream/more_tantivy.py whitespace
```

This is a difference in specified behavior between two libraries. The defect was in our first pass at porting one to the other. We found no evidence here of a defect in either upstream project. Token counts alone cannot establish token identity or offsets.

## Two more questions to try

- **Does a period distinguish two Kafka metrics names?** Run `python3 -m intent explain kafka.topic-collision left=. right=_`. The helper treats these separators alike. Swap the underscore for a hyphen and check the result.
- **Is 3 absent from a list containing 2 and NULL?** Run `python3 -m intent explain sqlite.not-in value=3 include_two=true include_null=true`. The SQL result is unknown. Change the final argument to false and the result becomes true.

The commands explain the contract. The [captured upstream comparisons](results.json) supply independent evidence for those cases.

# What could change in a rewrite?

Pick the behavior you care about. Each row shows one input, the expected result, and what could go wrong if your port behaves differently. Follow the link in the first column to see the exact rule and its limits.

[SQLite](#sqlite) · [Tantivy](#tantivy) · [Lucene](#lucene) · [Kafka](#kafka) · [PostgreSQL](#postgresql)

**Start here if you have a minute.** [See how a single space changes a search query](findings.md). Python's `split()` looks like an easy replacement for a tokenizer until you try a nonbreaking space.

Run the commands below from the repository root. Each `explain` command shows which rule produced an answer. To test actual code, [compare an implementation](#test-an-implementation).

## SQLite

**Why did a row disappear?** An exclusion list with a missing value can hide rows you expected to keep.

```sh
python3 -m intent explain sqlite.not-in value=3 include_two=true include_null=true
```

| Behavior | Input → result | Why it matters |
|---|---|---|
| [Exclusion lists](../contracts/sqlite/not-in/intent.toml) | `3 NOT IN (2, NULL)` → unknown | A `WHERE` filter drops this row. |
| [Distinct counts](../contracts/sqlite/count-distinct/intent.toml) | `2, NULL, 2` → 1 distinct value | Counting the missing value inflates totals. |
| [Pagination](../contracts/sqlite/limit-offset/intent.toml) | Five rows, `LIMIT -1 OFFSET 2` → 3 rows | Clamping the limit to zero hides the rest of the page. |
| [Ranking](../contracts/sqlite/window-rank/intent.toml) | Scores `0, 0, 1` → the last ranks third | Ties leave gaps in a leaderboard. |
| [Integer division](../contracts/sqlite/integer-division/intent.toml) | `-7 / 3` → `-2` | Python's `//` would give `-3`. |
| [Overflow](../contracts/sqlite/integer-overflow/intent.toml) | Largest signed 64-bit integer plus 1 → `real` | A wrapping addition would change the sign. |
| [Scientific notation](../contracts/sqlite/cast-exponent/intent.toml) | `CAST('12e3' AS INTEGER)` → `12` | Parsing as a float first gives 12,000. |
| [Rounding](../contracts/sqlite/round-halves/intent.toml) | `round(2.5)` → `3` | Rounding ties to even changes totals. |
| [Case matching](../contracts/sqlite/like-fold/intent.toml) | `'é' LIKE 'É'` → false by default | Unicode case folding would match extra rows. |
| [Text length](../contracts/sqlite/text-length/intent.toml) | `é`, then NUL, then `🌍!` → length 1 | Text after NUL contributes nothing to this count. |
| [Substring](../contracts/sqlite/substring/intent.toml) | `substr('Aé😀B', 4, -2)` → length 2 | A negative length selects characters before the start. |
| [Weekday](../contracts/sqlite/weekday/intent.toml) | Monday, Jan 1, 2024 → Monday, Jan 1 | Always skipping to the next Monday adds a week. |
| [Database pages](../contracts/sqlite/intent.toml) | Header bytes `00 01` → 65,536 bytes | Reading the field as 1 puts every later page at the wrong offset. |

## Tantivy

**Why does search miss a term?** The index and the query need to break text into words the same way. The number 160 below is the code point of a nonbreaking space.

```sh
python3 -m intent explain tantivy.whitespace separator=160
```

| Behavior | Input → result | Why it matters |
|---|---|---|
| [Whitespace](../contracts/tantivy/whitespace/intent.toml) | A and B with a nonbreaking space → 1 token | Python's `split()` would search for two terms. |
| [Simple tokenizer](../contracts/tantivy/simple-boundary/intent.toml) | `A_B` → 2 tokens | Treating underscores as letters keeps the identifier whole. |
| [Token length](../contracts/tantivy/intent.toml) | `é` at a 2-byte limit → dropped | A character count misses the strict byte limit. |
| [Filter order](../contracts/tantivy/filter-order/intent.toml) | Fold `é` to `e` before the same limit → kept | Reordering the filters changes which words survive. |
| [ASCII letters and digits](../contracts/tantivy/ascii-alnum/intent.toml) | Arabic digit `١` → dropped | A Unicode digit check would keep it. |
| [ASCII folding](../contracts/tantivy/ascii-fold/intent.toml) | `ß` → `ss` | A single character can occupy two output positions. |
| [Lowercase](../contracts/tantivy/lowercase/intent.toml) | `ΟΣ` → `οσ` | Word-aware casing may produce a different final sigma, `ς`. |
| [Stop words](../contracts/tantivy/stop-words/intent.toml) | `The` with `the` on the list → kept without lowercasing | Filter order affects common words. |
| [English stemming](../contracts/tantivy/english-stem/intent.toml) | `ponies` → `poni` | Searching for the dictionary form `pony` can miss this stem. |
| [Overlapping pairs](../contracts/tantivy/ngrams/intent.toml) | `éééé` → 3 pairs, or 1 in prefix mode | Generating every pair also indexes matches inside words. |

## Lucene

**How forgiving is a phrase search?** Swapping two neighboring words costs two moves. Lucene calls the allowed movement `slop`. Change it from 1 to 2 to see the match flip.

```sh
python3 -m intent explain lucene.phrase-slop gap=0 slop=1 reversed_order=true
```

| Behavior | Input → result | Why it matters |
|---|---|---|
| [Phrase order](../contracts/lucene/phrase-slop/intent.toml) | Search for `t1 t0` in `t0 t1` with one move → no match | Counting a swap as one move admits extra hits. |
| [Typo tolerance](../contracts/lucene/intent.toml) | Similarity 0.75, term length 3 → 0 edits | Four characters allow one edit, so short queries are stricter. |
| [Optional terms](../contracts/lucene/minimum-should/intent.toml) | Four optional terms, minimum 0, no hits → no match | A query containing only optional terms still needs a hit. |
| [Price range](../contracts/lucene/point-range/intent.toml) | Prices 0 through 8, bounds 3 through 3 → 1 hit | Excluding the upper bound loses an exact price. |
| [Field length](../contracts/lucene/norm-length/intent.toml) | 41 tokens stored in a norm byte → 40 on read | The stored length can lose precision. |
| [Packed integers](../contracts/lucene/packed-bytes/intent.toml) | Three 3-bit values → 2 bytes | The ninth bit needs another byte of storage. |
| [Latitude](../contracts/lucene/latitude/intent.toml) | +1° → 23,860,929 and −1° → −23,860,930 | Negating the positive encoding shifts the southern point by one grid step. |

## Kafka

**Why do two topics share a metric?** Compare the separators in `orders.eu` and `orders_eu`. These examples check client helpers without starting a broker.

```sh
python3 -m intent explain kafka.topic-collision left=. right=_
```

| Behavior | Input → result | Why it matters |
|---|---|---|
| [Topic names](../contracts/kafka/topic-collision/intent.toml) | `orders.eu` and `orders_eu` → same metrics name | A dashboard can conflate these names. |
| [Partition choice](../contracts/kafka/intent.toml) | Key hash `-1`, 10 partitions → partition 7 | Taking the absolute value would route the record to partition 1. |
| [Sequence numbers](../contracts/kafka/producer-sequence/intent.toml) | Advance 2,147,483,647 by 1 → 0 | Ordinary signed overflow would send a negative sequence. |
| [Retry delay](../contracts/kafka/retry-delay/intent.toml) | Start at 2 ms, attempt 12, cap 1,024 ms → 1,024 ms | Uncapped doubling would wait 8,192 ms. |
| [Quota](../contracts/kafka/quota/intent.toml) | Value 5, upper bound 5 → allowed | A strict comparison flags a false violation. |
| [Record format](../contracts/kafka/produce-format/intent.toml) | Produce request version 3 → format byte 2 | Copying the request version would label the records incorrectly. |
| [Signed integers](../contracts/kafka/varint-size/intent.toml) | `63` → 1 byte, `64` → 2 bytes | An unsigned size estimate undercounts at 64. |

## PostgreSQL

**Which day gets the event?** A timestamp one minute before midnight belongs to the previous day's final quarter hour. Minute zero below is midnight on January 1, 2000.

```sh
python3 -m intent explain postgres.date-bin minute=-1 stride=15
```

| Behavior | Input → result | Why it matters |
|---|---|---|
| [Time intervals](../contracts/postgres/date-bin/intent.toml) | Minute −1 in 15-minute intervals → starts at −15 | Truncating toward zero puts the event in the next day. |
| [Histogram](../contracts/postgres/width-bucket/intent.toml) | Value 12, four bins over `[0,12)` → bin 5 | The upper limit belongs in the overflow count. |
| [Range boundaries](../contracts/postgres/range-contains/intent.toml) | Is 5 in `[2,5)`? → false | Closing both ends can count a boundary twice. |
| [Number series](../contracts/postgres/series-count/intent.toml) | From 0 to 6 by 3 → 3 rows | An exclusive stop omits 6. |
| [Remainder](../contracts/postgres/intent.toml) | `-7 % 3` → `-1` | Python returns 2, which changes bucket assignments. |
| [Decimal rounding](../contracts/postgres/numeric-round/intent.toml) | Exact decimal `-2.5` → `-3` | A tie can move a negative amount farther from zero. |
| [Missing score](../contracts/postgres/greatest-null/intent.toml) | `GREATEST(NULL, -101)` → `-101` | A missing score still gets the floor. |
| [Change detection](../contracts/postgres/null-distinct/intent.toml) | `NULL IS DISTINCT FROM NULL` → false | Two missing values need no update. |
| [Array search](../contracts/postgres/array-position/intent.toml) | Find NULL in `[7,NULL,7,8,NULL]` from position 2 → 2 | Search includes the starting position and can match NULL. |
| [JSON lookup](../contracts/postgres/jsonb-index/intent.toml) | In `[5,null,9]`, index 1 → `null`, index 3 → missing | A default for absent data could overwrite an explicit JSON null. |
| [Trailing spaces](../contracts/postgres/bpchar-equality/intent.toml) | `a` with padding vs. `a` → equal in `char(4)`, unequal in `text` | Changing the column type can change joins. |
| [Empty fields](../contracts/postgres/split-part/intent.toml) | Second field of `solo::stop` split on `:` → empty string | Dropping empty fields shifts later columns. |
| [Substring](../contracts/postgres/substring-length/intent.toml) | Start at 0, request 3 characters → 2 returned | One requested position falls before the first character. |

## Test an implementation

From the repository root, try the SQLite exclusion rule against the SQLite library that comes with Python.

```sh
python3 -m intent compare sqlite.not-in -- python3 adapters/more_sqlite.py not-in
```

A match means the implementation agreed with the rule on every listed input. A mismatch gives you an input to replay. Check the [reference instructions](upstream.md) for the other libraries or [connect your own program](contracts.md#compare-a-program).

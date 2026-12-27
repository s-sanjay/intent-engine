"""Run each case through Tantivy's Rust analyzer using the Python binding."""
import json
import sys
from importlib.metadata import version

import tantivy as t

F = t.Filter
T = t.Tokenizer


def tokens(tokenizer, text, *filters):
    builder = t.TextAnalyzerBuilder(tokenizer)
    for item in filters:
        builder = builder.filter(item)
    return builder.build().analyze(text)


def reference(slug, row):
    if slug == "whitespace":
        return len(tokens(T.whitespace(), "A" + chr(row["separator"]) + "B"))
    if slug == "simple-boundary":
        return len(tokens(T.simple(), "A" + row["middle"] + "B"))
    if slug == "ngrams":
        tokenizer = T.ngram(row["width"], row["width"], row["prefix"])
        return len(tokens(tokenizer, "é" * row["length"]))
    if slug == "filter-order":
        filters = [F.ascii_fold(), F.remove_long(row["limit"])]
        if not row["fold_first"]:
            filters.reverse()
        return bool(tokens(T.raw(), "é" * row["count"], *filters))
    if slug == "stop-words":
        filters = [F.lowercase()] if row["lower"] else []
        return bool(tokens(T.raw(), row["token"], *filters, F.custom_stopword(["the", "is"])))
    if slug == "ascii-alnum":
        return bool(tokens(T.raw(), row["token"], F.alphanum_only()))
    filters = {"lowercase": F.lowercase, "ascii-fold": F.ascii_fold,
               "english-stem": lambda: F.stemmer("English")}
    result, = tokens(T.raw(), row["token"], filters[slug]())
    return result


if __name__ == "__main__":
    if version("tantivy") != "0.22.2":
        raise SystemExit("Expected tantivy==0.22.2")
    for line in sys.stdin:
        item = json.loads(line)
        slug, row = (sys.argv[1], item) if len(sys.argv) == 2 else (item["slug"], item["input"])
        print(json.dumps({"output": reference(slug, row)}))

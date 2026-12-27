"""Run two small Python rewrites against a bundled contract, without a checkout."""
from dataclasses import dataclass
from importlib.resources import files
from pathlib import Path
import tomllib
from typing import Callable

from .core import Contract, require, same
from .expressions import Value
from .review import compare_values


@dataclass(frozen=True)
class Demo:
    path: str
    question: str
    case: dict[str, Value]
    input_label: str
    reason: str
    fix: str
    rewrite: Callable[..., Value]


def split_words(fixed, separator):
    text = "A" + chr(separator) + "B"
    if not fixed:
        return len(text.split())
    # Only five ASCII characters separate words in this tokenizer.
    return len(text.translate(str.maketrans("\t\n\f\r", "    ")).split(" "))


def not_in(fixed, value, include_two, include_null):
    left = None if value == -1 else value
    choices = ([2] if include_two else []) + ([None] if include_null else [])
    if fixed and choices:
        if left is None or (left not in choices and None in choices):
            return "unknown"
    return "true" if left not in choices else "false"


def phrase(fixed, gap, slop, reversed_order):
    moves = gap + (2 if fixed and reversed_order else 0)
    return slop >= moves


def metrics(fixed, left, right):
    def key(separator):
        topic = f"orders{separator}eu"
        return topic.replace(".", "_") if fixed else topic
    return key(left) == key(right)


def padded(corrected, candidate, padding, fixed):
    text = candidate + " " * padding
    if corrected and fixed:
        text = text.rstrip(" ")
    return text == "a"


DEMOS = {
    "tantivy": Demo(
        "tantivy/whitespace", "Can changing one space change a search?",
        {"separator": 160}, "A and B with a nonbreaking space between them (U+00A0)",
        "Python split() makes two search terms. Tantivy keeps one.\n"
        "A query can now miss the term stored in the index.",
        "Split only on the five ASCII separators Tantivy uses.", split_words),
    "sqlite": Demo(
        "sqlite/not-in", "Would your filter accidentally include an extra row?",
        {"value": 3, "include_two": True, "include_null": True}, "3 NOT IN (2, NULL)",
        "Python finds no 3. SQL cannot tell whether the missing value is 3.\n"
        "A WHERE clause drops this row, but the first rewrite keeps it.",
        "Preserve SQL's unknown result when NULL leaves the answer open.", not_in),
    "lucene": Demo(
        "lucene/phrase-slop", "Does a reversed phrase still match?",
        {"gap": 0, "slop": 1, "reversed_order": True}, "Two adjacent words in reverse order, with one move allowed",
        "Counting only the gap lets this phrase match in the wrong order.\n"
        "Lucene charges one move for each word that trades places.",
        "Count two extra moves for reversing the pair.", phrase),
    "kafka": Demo(
        "kafka/topic-collision", "Can two topics share a name in your dashboard?",
        {"left": ".", "right": "_"}, "Do orders.eu and orders_eu collide in Kafka metrics?",
        "The topic names differ, but their metrics names coincide.\n"
        "A check that compares raw names misses the collision.",
        "Replace periods with underscores before comparing metrics names.", metrics),
    "postgres": Demo(
        "postgres/bpchar-equality", "Can a trailing space change a lookup?",
        {"candidate": "a", "padding": 1, "fixed": True}, "Does 'a ' equal 'a' in a CHAR(4) column?",
        "An exact string comparison misses a row PostgreSQL would return.\n"
        "CHAR ignores trailing padding. TEXT counts it.",
        "Trim trailing spaces only for fixed-width comparisons.", padded),
}


def contract_for(demo):
    # Wheels and zipapps contain the same TOMLs that the checkout uses.
    source = files("intent").joinpath("samples")
    if not source.is_dir():
        source = Path(__file__).resolve().parents[1] / "contracts"
    for part in demo.path.split("/"):
        source = source.joinpath(part)
    return Contract(tomllib.loads(source.joinpath("intent.toml").read_text(encoding="utf-8")))


def run(project):
    demo = DEMOS[project]
    contract = contract_for(demo)
    require(not contract.assess()["errors"], f"invalid demo contract {contract.id}")
    rows = list(contract.inputs())
    contract.validate(demo.case)
    idx = rows.index(demo.case)
    _, expected = contract.decide(demo.case)

    def display(value):
        if project == "tantivy":
            return f"{value} term" + ("s" if value != 1 else "")
        return str(value).lower()

    print(f"{contract.id}  ·  {demo.question}\n\n  {demo.input_label}")
    print(f"  Contract       {display(expected)}")
    for fixed, label in [(False, "First rewrite"), (True, "After fix")]:
        values = [demo.rewrite(fixed, **row) for row in rows]
        result = compare_values(contract, values)
        correct = contract.size - result["mismatches"]
        print(f"  {label:<14} {display(values[idx]):<9} {correct}/{contract.size} cases match")
        if result["ok"] != fixed or same(values[idx], expected) != fixed:
            print("Demo no longer reproduces the expected difference. Review the contract and rewrites.")
            return 1
    print(f"\n{demo.reason}\n\nFix  {demo.fix}")
    print("\nMore examples    " + "   ".join(name for name in DEMOS if name != project))
    return 0

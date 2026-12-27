"""A bounded expression language for executable intent rules.

Use Python syntax and floor division. Values are booleans, strings up to 1024
characters, or integers in [-2**63, 2**64 - 1]. Arithmetic never wraps. Shifts
take counts from 0 to 63. Comparisons require matching types. Boolean operators,
comparison chains and conditional expressions short-circuit. No calls, indexing,
attributes, containers, imports or access to Python globals are available.
"""
from __future__ import annotations

import ast
import operator
from collections.abc import Callable, Iterator

Value = int | bool | str
Expression = Callable[[dict[str, Value]], Value]


class ExpressionError(ValueError):
    """Invalid rule syntax, unknown names, or an invalid operation on inputs."""


_BINARY = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
    ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod,
    ast.BitAnd: operator.and_, ast.BitOr: operator.or_, ast.BitXor: operator.xor,
    ast.LShift: operator.lshift, ast.RShift: operator.rshift,
}
_COMPARE = {
    ast.Eq: operator.eq, ast.NotEq: operator.ne,
    ast.Lt: operator.lt, ast.LtE: operator.le,
    ast.Gt: operator.gt, ast.GtE: operator.ge,
}
_MUTATE = {
    ast.Eq: ast.NotEq, ast.NotEq: ast.Eq,
    ast.Lt: ast.LtE, ast.LtE: ast.Lt,
    ast.Gt: ast.GtE, ast.GtE: ast.Gt,
}


def _parse(source: str) -> ast.expr:
    if type(source) is not str or len(source) > 4096:
        raise ExpressionError("expected an expression string of at most 4096 characters")
    try:
        tree = ast.parse(source.strip(), mode="eval")
    except (SyntaxError, ValueError, RecursionError) as exc:
        raise ExpressionError(f"invalid expression syntax: {exc}") from exc
    if sum(1 for _ in ast.walk(tree)) > 256:
        raise ExpressionError("expression exceeds 256 syntax nodes")
    return tree.body


def _value(value: Value) -> Value:
    # Exact built-in types only. A subclass could implement arbitrary operators.
    if type(value) is bool:
        return value
    if type(value) is int:
        if not -(1 << 63) <= value < (1 << 64):
            raise ExpressionError("integer out of range")
        return value
    if type(value) is str:
        if len(value) > 1024:
            raise ExpressionError("string exceeds 1024 characters")
        return value
    raise ExpressionError("expected an integer, boolean or string")


def _integer(value: Value) -> int:
    if type(value) is not int:
        raise ExpressionError("expected an integer operand")
    return value


def _boolean(value: Value) -> bool:
    if type(value) is not bool:
        raise ExpressionError("expected a boolean condition")
    return value


def _compile(node: ast.expr, names: set[str], depth: int = 1) -> Expression:
    if depth > 32:
        raise ExpressionError("expression exceeds 32 levels")

    def child(part):
        return _compile(part, names, depth + 1)

    if isinstance(node, ast.Constant):
        value = _value(node.value)
        return lambda inputs: value

    if isinstance(node, ast.Name):
        name = node.id
        if name not in names:
            raise ExpressionError(f"unknown name: {name}")

        def lookup(inputs):
            if name not in inputs:
                raise ExpressionError(f"missing input: {name}")
            return _value(inputs[name])

        return lookup

    if isinstance(node, ast.UnaryOp):
        operand = child(node.operand)
        if isinstance(node.op, ast.Not):
            return lambda inputs: not _boolean(operand(inputs))
        if isinstance(node.op, ast.USub):
            return lambda inputs: _value(-_integer(operand(inputs)))

    if isinstance(node, ast.BinOp) and type(node.op) in _BINARY:
        op = _BINARY[type(node.op)]
        left, right = child(node.left), child(node.right)

        def binary(inputs):
            a, b = _integer(left(inputs)), _integer(right(inputs))
            if op in (operator.lshift, operator.rshift) and not 0 <= b <= 63:
                raise ExpressionError("shift count must be between 0 and 63")
            if op in (operator.floordiv, operator.mod) and b == 0:
                raise ExpressionError("division by zero")
            return _value(op(a, b))

        return binary

    if isinstance(node, ast.BoolOp):
        parts = tuple(child(part) for part in node.values)
        combine = all if isinstance(node.op, ast.And) else any
        return lambda inputs: combine(_boolean(part(inputs)) for part in parts)

    if isinstance(node, ast.IfExp):
        test, yes, no = child(node.test), child(node.body), child(node.orelse)
        return lambda inputs: yes(inputs) if _boolean(test(inputs)) else no(inputs)

    if isinstance(node, ast.Compare):
        if any(type(op) not in _COMPARE for op in node.ops):
            raise ExpressionError("unsupported comparison")
        first = child(node.left)
        pairs = tuple((_COMPARE[type(op)], child(part))
                      for op, part in zip(node.ops, node.comparators))

        def compare(inputs):
            a = first(inputs)
            for op, right in pairs:
                b = right(inputs)
                if type(a) is not type(b):
                    raise ExpressionError("comparison requires matching types")
                if type(a) is bool and op not in (operator.eq, operator.ne):
                    raise ExpressionError("booleans have no ordering")
                if not op(a, b):
                    return False
                a = b
            return True

        return compare

    raise ExpressionError(f"unsupported expression: {type(node).__name__}")


def compile_expr(source: str, names: set[str]) -> Expression:
    """Check syntax and names now, then check operand types as branches run."""
    execute = _compile(_parse(source), names)

    def run(inputs):
        if type(inputs) is not dict:
            raise ExpressionError("inputs must be a dictionary")
        return execute(inputs)

    return run


def comparison_mutations(source: str) -> Iterator[str]:
    """Change one equality or inclusive/exclusive boundary at a time."""
    tree = _parse(source)
    _compile(tree, {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)})
    for node in ast.walk(tree):
        if isinstance(node, ast.Compare):
            for i, op in enumerate(node.ops):
                node.ops[i] = _MUTATE[type(op)]()
                alternative = ast.unparse(tree)
                node.ops[i] = op
                if len(alternative) <= 4096:
                    yield alternative


def arithmetic_mutations(source: str) -> Iterator[str]:
    """Simulate one arithmetic or bitwise operator mixup at a time."""
    replacements = {
        ast.Mult: ast.Add, ast.Add: ast.Sub, ast.Sub: ast.Add,
        ast.Mod: ast.FloorDiv, ast.FloorDiv: ast.Mod,
        ast.BitAnd: ast.BitOr, ast.BitOr: ast.BitAnd, ast.BitXor: ast.BitOr,
        ast.LShift: ast.RShift, ast.RShift: ast.LShift,
    }
    tree = _parse(source)
    for node in ast.walk(tree):
        if isinstance(node, ast.BinOp) and type(node.op) in replacements:
            old = node.op
            node.op = replacements[type(old)]()
            alternative = ast.unparse(tree)
            node.op = old
            if len(alternative) <= 4096:
                yield alternative

"""Minimal validation for Pass 6/7 structured expression ASTs, conditions, and complexity bounds.

Preserves compatibility with existing Pass 4-6 expressions (symbol, number, not, and, or, eq,
lt, le, add, mul) and adds only the operators required by Pass 7 chapter-readiness records.
Unsupported operators or malformed bindings raise ValueError rather than evaluating silently.
"""
from __future__ import annotations

from decimal import Decimal, InvalidOperation

# Mapping: op -> (min_arity, max_arity) where max_arity=None means unbounded.
UNARY_OPS = {"not", "len", "log2", "floor", "ceil", "big_o", "big_theta"}
BINARY_OPS = {"eq", "ne", "lt", "le", "gt", "ge", "sub", "div", "implies", "iff", "index", "member", "apply"}
NARY_OPS = {"and", "or", "add", "mul"}
QUANTIFIER_OPS = {"forall", "exists"}
VALID_CONDITION_ROLES = {"precondition", "postcondition", "invariant", "variant", "assumption"}
VALID_COMPLEXITY_CASES = {"worst", "average", "best", "amortized", "scoped"}
REQUIRED_COMPLEXITY_FIELDS = (
    "measuredQuantity",
    "case",
    "variable",
    "variableMeaning",
    "bound",
    "model",
    "assumptions",
)


def validate_expression(node: object, *, bound_vars: frozenset[str] = frozenset(), free_vars: frozenset[str] | None = None) -> None:
    """Validate syntax and optional declared symbol scope; not semantic typing or proof."""
    if not isinstance(node, dict):
        raise ValueError(f"Expression node must be a dict, got {type(node).__name__}")
    op = node.get("op")
    if not isinstance(op, str) or not op:
        raise ValueError(f"Expression node missing non-empty 'op': {node!r}")

    expected = {"op", "value"} if op in {"symbol", "number"} else ({"op", "bindings", "body"} if op in QUANTIFIER_OPS else {"op", "args"})
    if set(node) - expected:
        raise ValueError(f"Unexpected fields in {op}: {set(node) - expected}")

    if op == "symbol":
        val = node.get("value")
        if not isinstance(val, str) or not val.strip():
            raise ValueError(f"symbol node requires non-empty string 'value': {node!r}")
        if free_vars is not None and val not in free_vars and val not in bound_vars:
            raise ValueError(f"Undeclared symbol: {val!r}")
        return

    if op == "number":
        val = node.get("value")
        if not isinstance(val, (str, int, float)) or isinstance(val, bool) or str(val).strip() == "":
            raise ValueError(f"number node requires numeric or numeric-string 'value': {node!r}")
        try:
            if not Decimal(str(val)).is_finite():
                raise ValueError(f"Nonfinite number: {val!r}")
        except InvalidOperation as exc:
            raise ValueError(f"Invalid numeric literal: {val!r}") from exc
        return

    if op in QUANTIFIER_OPS:
        bindings = node.get("bindings")
        if not isinstance(bindings, list) or not bindings:
            raise ValueError(f"Quantifier '{op}' requires a non-empty 'bindings' list: {node!r}")
        new_vars = set(bound_vars)
        for binding in bindings:
            if not isinstance(binding, dict):
                raise ValueError(f"Quantifier binding must be a dict: {binding!r}")
            var = binding.get("var")
            domain = binding.get("domain")
            if not isinstance(var, str) or not var.strip():
                raise ValueError(f"Quantifier binding missing non-empty 'var': {binding!r}")
            if not isinstance(domain, str) or not domain.strip():
                raise ValueError(f"Quantifier binding missing non-empty 'domain': {binding!r}")
            if set(binding) != {"var", "domain"}:
                raise ValueError(f"Unexpected binding fields: {binding!r}")
            if var in new_vars or (free_vars is not None and var in free_vars):
                raise ValueError(f"Duplicate or shadowing binding: {var!r}")
            new_vars.add(var)
        body = node.get("body")
        if body is None:
            raise ValueError(f"Quantifier '{op}' requires a 'body' expression: {node!r}")
        validate_expression(body, bound_vars=frozenset(new_vars), free_vars=free_vars)
        return

    args = node.get("args")
    if not isinstance(args, list):
        raise ValueError(f"Operator '{op}' requires an 'args' list: {node!r}")

    if op in UNARY_OPS:
        if len(args) != 1:
            raise ValueError(f"Unary operator '{op}' requires exactly 1 argument, got {len(args)}")
    elif op in BINARY_OPS:
        if len(args) != 2:
            raise ValueError(f"Binary operator '{op}' requires exactly 2 arguments, got {len(args)}")
    elif op in NARY_OPS:
        if len(args) < 2:
            raise ValueError(f"N-ary operator '{op}' requires at least 2 arguments, got {len(args)}")
    else:
        raise ValueError(f"Unsupported expression operator: '{op}'")

    for child in args:
        validate_expression(child, bound_vars=bound_vars, free_vars=free_vars)


def validate_conditions(conditions: object, *, free_vars: frozenset[str] | None = None) -> None:
    """Validate optional condition entries preserving role, prose text, and optional AST."""
    if not isinstance(conditions, list) or not conditions:
        raise ValueError("'conditions' must be a non-empty list when present")
    for item in conditions:
        if not isinstance(item, dict):
            raise ValueError(f"Condition entry must be a dict: {item!r}")
        role = item.get("role")
        text = item.get("text")
        if role not in VALID_CONDITION_ROLES:
            raise ValueError(f"Invalid condition role: {role!r}")
        if not isinstance(text, str) or not text.strip():
            raise ValueError(f"Condition entry requires non-empty prose 'text': {item!r}")
        if "expression" in item:
            validate_expression(item["expression"], free_vars=free_vars)


def validate_complexity(claims: object, *, free_vars: frozenset[str] | None = None) -> None:
    """Validate structured complexity claims ensuring quantity/case/model separation."""
    if not isinstance(claims, list) or not claims:
        raise ValueError("'complexity' must be a non-empty list when present")
    for item in claims:
        if not isinstance(item, dict):
            raise ValueError(f"Complexity claim must be a dict: {item!r}")
        for field in REQUIRED_COMPLEXITY_FIELDS:
            val = item.get(field)
            if field == "assumptions":
                if not isinstance(val, list) or not all(isinstance(x, str) and x.strip() for x in val):
                    raise ValueError(f"Complexity claim 'assumptions' must be a list of non-empty strings: {item!r}")
            elif not isinstance(val, str) or not val.strip():
                raise ValueError(f"Complexity claim missing non-empty '{field}': {item!r}")
        if item["case"] not in VALID_COMPLEXITY_CASES:
            raise ValueError(f"Invalid complexity case: {item['case']!r}")
        if "boundExpression" in item:
            validate_expression(item["boundExpression"], free_vars=free_vars)

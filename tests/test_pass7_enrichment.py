"""Positive, negative, and scientific-regression tests for Pass 7 chapter-readiness enrichment."""
import json
import pytest

from pipeline.common import ROOT, read
from pipeline.curate.expression_ast import (
    validate_complexity,
    validate_conditions,
    validate_expression,
)
from pipeline.curate.profiles_pass7 import entries, make_entry


def test_pass6_expressions_remain_valid():
    exprs = read(ROOT / "reviews/approved/pass6/expressions.json")
    assert exprs
    for slug, node in exprs.items():
        validate_expression(node)


def test_pass7_entries_all_validate_and_stay_editorial_candidates():
    items = list(entries())
    assert len(items) >= 12
    ids = set()
    for item in items:
        assert item["id"] not in ids
        ids.add(item["id"])
        assert item["id"].startswith("https://curricula.live/id/formal-sciences/article/pass7/")
        assert item["sourceIri"].startswith("https://")
        assert item["scopeNote"].strip()
        assert item["text"].strip()
        assert "reviewState" not in item  # set strictly to editorial-candidate on publish


def test_expression_ast_rejects_unsupported_and_malformed_nodes():
    with pytest.raises(ValueError, match="Unsupported expression operator"):
        validate_expression({"op": "unknown_op", "args": [{"op": "symbol", "value": "x"}]})
    with pytest.raises(ValueError, match="Binary operator 'implies'"):
        validate_expression({"op": "implies", "args": [{"op": "symbol", "value": "p"}]})
    with pytest.raises(ValueError, match="Unary operator 'len'"):
        validate_expression(
            {"op": "len", "args": [{"op": "symbol", "value": "A"}, {"op": "symbol", "value": "B"}]}
        )
    with pytest.raises(ValueError, match="bindings"):
        validate_expression({"op": "forall", "body": {"op": "symbol", "value": "p"}})
    with pytest.raises(ValueError, match="domain"):
        validate_expression(
            {
                "op": "exists",
                "bindings": [{"var": "x"}],
                "body": {"op": "symbol", "value": "p"},
            }
        )


def test_structured_conditions_require_prose_and_valid_role():
    validate_conditions(
        [
            {
                "role": "invariant",
                "text": "If target is in A, it lies in [L, U).",
                "expression": {"op": "lt", "args": [{"op": "symbol", "value": "L"}, {"op": "symbol", "value": "U"}]},
            }
        ]
    )
    with pytest.raises(ValueError, match="Invalid condition role"):
        validate_conditions([{"role": "guess", "text": "Bad role"}])
    with pytest.raises(ValueError, match="prose 'text'"):
        validate_conditions([{"role": "precondition", "text": "   "}])


def test_complexity_validation_enforces_quantity_case_and_model():
    validate_complexity(
        [
            {
                "measuredQuantity": "key comparisons",
                "case": "worst",
                "variable": "n",
                "variableMeaning": "array length",
                "bound": "O(log2(n+1))",
                "model": "comparison model",
                "assumptions": ["Input is sorted."],
            }
        ]
    )
    with pytest.raises(ValueError, match="missing non-empty 'model'"):
        validate_complexity(
            [
                {
                    "measuredQuantity": "running time",
                    "case": "worst",
                    "variable": "n",
                    "variableMeaning": "array length",
                    "bound": "O(log n)",
                    "model": "",
                    "assumptions": ["Input is sorted."],
                }
            ]
        )
    with pytest.raises(ValueError, match="Invalid complexity case"):
        validate_complexity(
            [
                {
                    "measuredQuantity": "running time",
                    "case": "typical",
                    "variable": "n",
                    "variableMeaning": "array length",
                    "bound": "O(log n)",
                    "model": "word RAM",
                    "assumptions": ["Input is sorted."],
                }
            ]
        )


def test_editorial_gate_blocks_self_promotion():
    with pytest.raises(ValueError, match="self-promote"):
        make_entry(
            {
                "concept": "binary-search",
                "key": "bad-promotion",
                "kind": "observation",
                "title": "Attempted promotion",
                "sourceIri": "https://xlinux.nist.gov/dads/",
                "scopeNote": "Test scope.",
                "claimScope": "scoped",
                "text": "Should be rejected.",
                "reviewState": "published-reviewed",
            }
        )


def test_scientific_regression_distinctions_present():
    by_key = {item["id"].split("/pass7/")[1]: item for item in entries()}

    bs = by_key["binary-search/termination-and-representation-bounds"]
    assert any(c["role"] == "precondition" and "expression" in c for c in bs["conditions"])
    assert any(c["role"] == "variant" and "expression" in c for c in bs["conditions"])
    assert "linked list" in bs["text"].lower()
    assert "duplicate" in bs["text"].lower()
    assert "empty" in bs["text"].lower()
    comp_quantities = {c["measuredQuantity"] for c in bs["complexity"]}
    assert "key comparisons" in comp_quantities
    assert "running time" in comp_quantities

    ls = by_key["linear-search/unsorted-input-and-complexity"]
    assert "does not require" in ls["text"].lower()
    assert "empty" in ls["text"].lower()
    assert "duplicate" in ls["text"].lower()

    li = by_key["loop-invariant/partial-not-total"]
    assert "does not" in li["title"].lower()
    assert "while (true)" in li["text"].lower()

    sc = by_key["opencs-c13317/search-contract-variants"]
    assert "arbitrary-match" in sc["text"].lower()
    assert "first-match" in sc["text"].lower()


@pytest.mark.parametrize("node", [
    {"op": "number", "value": "not-a-number"},
    {"op": "number", "value": "NaN"},
    {"op": "number", "value": "1", "body": {"op": "number", "value": "2"}},
    {"op": "symbol", "value": "undeclared"},
    {"op": "forall", "bindings": [{"var":"x","domain":"integer"}, {"var":"x","domain":"integer"}],
     "body":{"op":"symbol","value":"x"}},
])
def test_pass7_rejects_malformed_or_undeclared_expressions(node):
    with pytest.raises(ValueError):
        validate_expression(node, free_vars=frozenset())


def test_pass7_membership_and_function_application_are_structured():
    by_key = {item["id"].split("/pass7/")[1]: item for item in entries()}
    ext = by_key["set/extensionality-definition"]["expression"]
    assert ext["args"][1]["body"]["args"][0]["op"] == "member"
    big_o = by_key["algo-big-o/formal-quantifier-definition"]["expression"]
    assert big_o["args"][0]["op"] == "member"
    assert big_o["args"][1]["body"]["body"]["args"][1]["args"][0]["op"] == "apply"
    search = by_key["opencs-c13317/search-contract-variants"]["conditions"][1]["expression"]
    assert search["op"] == "or"
    absent = search["args"][1]
    assert absent["args"][0]["args"][1]["value"] == "-1"
    assert absent["args"][1]["op"] == "forall"

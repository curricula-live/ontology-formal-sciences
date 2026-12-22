"""Bounded semantic smoke checks of the authored Pass 7 search/order ASTs.

These checks evaluate only a finite integer domain and a small operator fragment.
They are not proofs, a general interpreter, or publication approval.
"""
from bisect import bisect_left
from itertools import product, permutations

from pipeline.curate.profiles_pass7 import entries


def article(key):
    return next(row for row in entries() if row["id"].endswith("/" + key))


def evaluate(node, env, domain):
    op = node["op"]
    if op == "symbol":
        return env[node["value"]]
    if op == "number":
        return int(node["value"])
    if op == "forall":
        names = [b["var"] for b in node["bindings"]]
        assert all(b["domain"] == "integer" for b in node["bindings"])
        return all(evaluate(node["body"], env | dict(zip(names, values)), domain)
                   for values in product(domain, repeat=len(names)))
    args = node["args"]
    if op == "and":
        return all(evaluate(a, env, domain) for a in args)
    if op == "or":
        return any(evaluate(a, env, domain) for a in args)
    if op == "implies":
        return not evaluate(args[0], env, domain) or evaluate(args[1], env, domain)
    vals = [evaluate(a, env, domain) for a in args]
    if op == "index":
        a, i = vals
        assert 0 <= i < len(a), (a, i)
        return a[i]
    if op == "apply":
        return vals[0][vals[1]]
    if op == "len":
        return len(vals[0])
    x, y = vals
    return {"eq": lambda: x == y, "ne": lambda: x != y, "lt": lambda: x < y,
            "le": lambda: x <= y, "ge": lambda: x >= y, "gt": lambda: x > y,
            "add": lambda: x + y, "sub": lambda: x - y}[op]()


def test_sortedness_expression_agrees_with_sorted_oracle():
    expr = article("adjacent-order-test")["expression"]
    for n in range(6):
        for a in product(range(3), repeat=n):
            assert evaluate(expr, {"A": a, "n": n}, range(-1, n + 2)) == (list(a) == sorted(a))


def test_boundary_search_preserves_actual_article_invariants():
    item = article("first-not-less-boundary")
    invariants = [c["expression"] for c in item["conditions"] if c["role"] == "invariant"]
    post = next(c["expression"] for c in item["conditions"] if c["role"] == "postcondition")
    for n in range(6):
        for raw in product(range(3), repeat=n):
            a = sorted(raw)
            for k in range(-1, 4):
                lo, hi = 0, n
                domain = range(-1, n + 2)
                while True:
                    env = {"A": a, "n": n, "k": k, "L": lo, "U": hi}
                    assert all(evaluate(expr, env, domain) for expr in invariants)
                    if lo == hi:
                        break
                    width = hi - lo
                    mid = (lo + hi) // 2
                    if a[mid] < k:
                        lo = mid + 1
                    else:
                        hi = mid
                    assert hi - lo < width
                assert lo == bisect_left(a, k)
                assert evaluate(post, env | {"p": lo}, domain)


def test_equality_search_invariant_and_absence_against_membership():
    item = article("excluded-range-invariant")
    inv = [c["expression"] for c in item["conditions"] if c["role"] == "invariant"]
    for n in range(5):
        for raw in product(range(3), repeat=n):
            a = sorted(raw)
            for k in range(-1, 4):
                lo, hi = 0, n
                found = False
                while True:
                    assert all(evaluate(expr, {"A": a, "n": n, "k": k, "L": lo, "U": hi},
                                        range(-1, n + 2)) for expr in inv)
                    if lo == hi:
                        break
                    mid = (lo + hi) // 2
                    if a[mid] == k:
                        found = True
                        break
                    if a[mid] < k:
                        lo = mid + 1
                    else:
                        hi = mid
                assert found == (k in a)


def test_stability_expression_distinguishes_sorted_permutations():
    expr = article("equal-key-occurrences")["expression"]
    for n in range(5):
        for a in product(range(2), repeat=n):
            stable = tuple(sorted(range(n), key=lambda i: a[i]))
            for output in permutations(range(n)):
                if [a[i] for i in output] != sorted(a):
                    continue
                p = {i: j for j, i in enumerate(output)}
                assert evaluate(expr, {"A": a, "n": n, "p": p}, range(-1, n + 2)) == (output == stable)


def test_new_entries_have_distinct_ids_and_candidates_only():
    rows = list(entries())
    assert len({row["id"] for row in rows}) == len(rows)
    assert all("reviewState" not in row for row in rows)

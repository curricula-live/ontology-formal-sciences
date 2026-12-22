"""Finite semantic checks for the Pass 7 discrete-foundations articles.

Exhaustive only over the stated small carriers. Not a general evaluator,
mathematical proof, formal verification or publication decision.
"""
from itertools import product, permutations

from pipeline.curate.profiles_pass7 import entries


def article(concept, key):
    return next(row for row in entries() if row["id"].endswith("/" + concept + "/" + key))


def evaluate(node, env, domains):
    op = node["op"]
    if op == "symbol":
        return env[node["value"]]
    if op == "number":
        return int(node["value"])
    if op in ("forall", "exists"):
        bindings = node["bindings"]
        names = [b["var"] for b in bindings]
        values = [domains[b["domain"]] for b in bindings]
        verdicts = (evaluate(node["body"], env | dict(zip(names, combination)), domains)
                    for combination in product(*values))
        return all(verdicts) if op == "forall" else any(verdicts)
    args = node["args"]
    if op == "and":
        return all(evaluate(a, env, domains) for a in args)
    if op == "or":
        return any(evaluate(a, env, domains) for a in args)
    if op == "not":
        return not evaluate(args[0], env, domains)
    if op == "implies":
        return not evaluate(args[0], env, domains) or evaluate(args[1], env, domains)
    vals = [evaluate(a, env, domains) for a in args]
    if op == "apply":
        return vals[0][vals[1]] if isinstance(vals[0], dict) else vals[0](vals[1])
    if op == "index":
        a, i = vals
        assert 0 <= i < len(a)
        return a[i]
    if op == "len":
        return len(vals[0])
    x, y = vals
    return {"eq": lambda: x == y, "ne": lambda: x != y, "iff": lambda: x == y,
            "member": lambda: x in y, "add": lambda: x + y,
            "lt": lambda: x < y, "le": lambda: x <= y}[op]()


def subsets(carrier):
    return [frozenset(x for x, bit in zip(carrier, bits) if bit)
            for bits in product((False, True), repeat=len(carrier))]


def test_set_operations_and_inclusion_against_python_sets():
    u = tuple(range(3))
    candidates = subsets(u)
    checks = [
        ("set-union", lambda a, b: a | b),
        ("set-intersection", lambda a, b: a & b),
        ("set-difference", lambda a, b: a - b),
    ]
    inclusion = article("subset-relation", "membership-implication")["expression"]
    proper = article("proper-subset-relation", "strict-inclusion-witness")["expression"]
    characterization = article("proper-subset-characterization", "inclusion-plus-distinctness")["expression"]
    empty = article("empty-set", "empty-membership-and-singleton")["expression"]
    power = article("power-set", "subsets-as-elements")["expression"]
    for a in candidates:
        assert evaluate(empty, {"E": a}, {"U": u}) == (not a)
        for b in candidates:
            env = {"A": a, "B": b}
            assert evaluate(inclusion, env, {"U": u}) == (a <= b)
            assert evaluate(proper, env, {"U": u}) == (a < b)
            assert evaluate(characterization, env, {"U": u})
            assert evaluate(power, {"A": a, "S": b, "P": set(subsets(tuple(a)))}, {"U": u})
            for concept, oracle in checks:
                expr = article(concept, "membership-characterization")["expression"]
                for c in candidates:
                    assert evaluate(expr, env | {"C": c}, {"U": u}) == (c == oracle(a, b))


def test_relation_laws_exhaustively_on_three_elements():
    a = tuple(range(3))
    pairs = tuple(product(a, repeat=2))
    t = article("relation-transitivity", "composable-pair-condition")["expression"]
    e = article("math-equivalence-relation", "three-law-characterization")["expression"]
    p = article("partial-order", "three-law-characterization")["expression"]
    total = article("partial-order", "totality-additional-obligation")["expression"]
    diagonal = {(x, x) for x in a}
    for r in subsets(pairs):
        env = {"R": {x: {y: (x, y) in r for y in a} for x in a}}
        inverse = {(y, x) for x, y in r}
        square = {(x, z) for x, y in r for y2, z in r if y == y2}
        transitive = square <= r
        reflexive = diagonal <= r
        symmetric = r == inverse
        antisymmetric = (r & inverse) <= diagonal
        assert evaluate(t, env, {"A": a}) == transitive
        assert evaluate(e, env, {"A": a}) == (reflexive and symmetric and transitive)
        assert evaluate(p, env, {"A": a}) == (reflexive and antisymmetric and transitive)
        assert evaluate(total, env, {"A": a}) == (r | inverse == set(pairs))


def test_partition_laws_exhaustively_on_three_elements():
    a = tuple(range(3))
    expr = article("set-partition", "unique-block-membership")["expression"]
    for family in subsets(subsets(a)):
        flattened = [x for block in family for x in block]
        expected = all(family) and sorted(flattened) == list(a)
        assert evaluate(expr, {}, {"A": a, "F": tuple(family)}) == expected


def test_total_single_valued_relation_against_fiber_sizes():
    a, b = tuple(range(2)), tuple(range(3))
    expr = article("function", "total-single-valued-relation")["expression"]
    for r in subsets(tuple(product(a, b))):
        env = {"R": {x: {y: (x, y) in r for y in b} for x in a}}
        assert evaluate(expr, env, {"A": a, "B": b}) == all(
            sum(x == first for first, _ in r) == 1 for x in a)


def test_function_properties_against_image_sizes():
    injective = article("function", "injectivity-condition")["expression"]
    surjective = article("function", "surjectivity-condition")["expression"]
    inverse = article("function", "bijection-and-inverse")["expression"]
    for n, m in product(range(4), repeat=2):
        a, b = tuple(range(n)), tuple(range(m))
        for outputs in product(b, repeat=n):
            f = dict(zip(a, outputs))
            domains = {"A": a, "B": b}
            inj = len(set(outputs)) == len(a)
            surj = set(outputs) == set(b)
            assert evaluate(injective, {"f": f}, domains) == inj
            assert evaluate(surjective, {"f": f}, domains) == surj
            if inj and surj:
                g = {y: x for x, y in f.items()}
                assert evaluate(inverse, {"f": f, "g": g}, domains)
                for other in product(a, repeat=m):
                    candidate = dict(zip(b, other))
                    assert evaluate(inverse, {"f": f, "g": candidate}, domains) == (candidate == g)


def test_composition_and_identity_laws_on_small_carriers():
    a = tuple(range(3))
    comp = article("function-composition", "domain-compatibility-and-order")["expression"]
    identity = article("identity-function", "identity-neutral-for-composition")["expression"]
    for fvals in product(a, repeat=3):
        f = dict(zip(a, fvals))
        assert evaluate(identity, {"f": f, "iA": dict(zip(a, a)), "iB": dict(zip(a, a))}, {"A": a})
        for gvals in product(a, repeat=3):
            g = dict(zip(a, gvals))
            h = {x: g[f[x]] for x in a}
            assert evaluate(comp, {"f": f, "g": g, "h": h}, {"A": a})
            incorrect = h | {0: (h[0] + 1) % 3}
            assert not evaluate(comp, {"f": f, "g": g, "h": incorrect}, {"A": a})


def test_permutations_and_sequences_against_independent_oracles():
    perm = article("permutation", "finite-bijection-occurrence-view")["expression"]
    seq = article("finite-sequence", "indexed-family-not-set")["expression"]
    for n in range(5):
        a = tuple(range(n))
        expected = set(permutations(a))
        for outputs in product(a, repeat=n):
            assert evaluate(perm, {"f": dict(zip(a, outputs))}, {"A": a}) == (outputs in expected)
        for x, y in product(product(range(2), repeat=n), repeat=2):
            assert evaluate(seq, {"a": x, "b": y, "n": n}, {"integer": range(-1, n+1)})


def test_induction_step_without_base_is_not_enough():
    ordinary = article("logic-proof-induction", "base-step-conclusion")["expression"]
    assert ordinary["op"] == "implies"
    premise, conclusion = ordinary["args"]
    assert premise["op"] == "and"
    base, step = premise["args"]
    env = {"P": lambda n: n >= 1}
    domains = {"nonnegative_integer": range(6)}
    assert not evaluate(base, env, domains)
    assert evaluate(step, env, domains)
    assert not evaluate(conclusion, env, domains)

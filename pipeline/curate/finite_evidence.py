"""Checked Boolean identities and scoped textbook specifications for Pass 3."""
import argparse
from itertools import product
from pathlib import Path

from rdflib import Literal, RDF, SKOS, URIRef
from rdflib.namespace import DCTERMS, PROV

from pipeline.common import BASE, C, V, checksum, write
from pipeline.package_check import verify

ARTICLE = BASE + "article/pass3/"
RULE = ARTICLE + "rule/finite-boolean-exhaustion-v1"
LOGIC_SOURCE = "https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.22.2"
HISTORICAL = "https://curricula.live/knowledge/computing/record/"
NIST = "https://xlinux.nist.gov/dads/"
BOOLEAN_SCOPE = "For all p and q in the two-valued Boolean model; exhaustive evaluation of all four ordered assignments."
VARIABLES = ("p", "q")


def symbol(value):
    return {"op": "symbol", "value": value}


def expression(op, *args):
    return {"op": op, "args": list(args)}


def evaluate(node, environment):
    op = node["op"]
    if op == "symbol":
        return environment[node["value"]]
    values = [evaluate(child, environment) for child in node["args"]]
    match op, values:
        case "not", [p]:
            return not p
        case "and", [p, q]:
            return p and q
        case "or", [p, q]:
            return p or q
        case "eq", [p, q]:
            return p == q
    raise ValueError(f"Unsupported Boolean expression: {node}")


def exhaust(claim):
    witnesses = []
    left, right = claim["args"]
    if claim["op"] != "eq":
        raise ValueError("The finite Boolean rule requires an equation")
    for p, q in product((False, True), repeat=2):
        env = dict(zip(VARIABLES, (p, q)))
        lvalue, rvalue = evaluate(left, env), evaluate(right, env)
        if lvalue != rvalue:
            raise ValueError(f"Counterexample p={p}, q={q}: {claim}")
        witnesses.append((p, q, lvalue))
    return witnesses


def finite_articles():
    p, q = map(symbol, VARIABLES)
    neg_p, neg_q = expression("not", p), expression("not", q)
    conjunction = expression("and", p, q)
    disjunction = expression("or", p, q)
    forms = [
        ("de-morgan-conjunction-law", "De Morgan’s conjunction law",
         expression("not", conjunction), expression("or", neg_p, neg_q)),
        ("de-morgan-disjunction-law", "De Morgan’s disjunction law",
         expression("not", disjunction), expression("and", neg_p, neg_q)),
        ("gate-xor", "Exclusive disjunction in terms of conjunction, disjunction and negation",
         expression("and", disjunction, expression("not", conjunction)),
         expression("or", expression("and", p, neg_q), expression("and", neg_p, q))),
    ]
    for slug, title, left, right in forms:
        record = ARTICLE + slug + "/identity"
        claim = expression("eq", left, right)
        premises = []
        for i, (x, y, value) in enumerate(exhaust(claim), start=1):
            premises.append({"assertionIri": f"{record}/row/{i}",
                             "text": f"For p={str(x).lower()} and q={str(y).lower()}, both sides are {str(value).lower()}."})
        yield slug, {
            "id": record, "kind": "proposition", "title": title, "language": "en",
            "sourceIri": LOGIC_SOURCE, "claimScope": "conditional", "scopeNote": BOOLEAN_SCOPE,
            "expression": claim, "quantifiedVariables": list(VARIABLES),
            "derivation": {"status": "checked", "ruleIri": RULE,
                           "ruleLabel": "Exhaustion over all Boolean assignments", "premises": premises},
        }


def specification(slug, title, source, legacy, scope, text, conditions):
    return slug, {
        "id": ARTICLE + slug + "/specification", "kind": "specification", "title": title,
        "language": "en", "sourceIri": source, "claimScope": "algorithm-variant", "scopeNote": scope,
        "text": text, "historicalContextIri": HISTORICAL + legacy,
        "conditions": [{"role": role, "text": statement} for role, statement in conditions],
    }


def specifications():
    yield specification(
        "linear-search", "First-match linear search", NIST + "HTML/linearSearch.html",
        "d3efc968-effb-5a29-a6ff-a0b29bb019fd", "Finite zero-indexed sequence A of length n and a total match predicate.",
        "Check A[i] in order for i = 0, …, n − 1. Return Found(i) at the first match; return Absent after exhaustion.",
        [("precondition", "A can be read at every index 0 ≤ i < n; the match predicate terminates and does not change A."),
         ("invariant", "Before testing i, the indices 0 to i−1 exist and none matches the target."),
         ("postcondition", "Found(i) identifies the least matching index; Absent means there is no matching index.")],
    )
    yield specification(
        "stack-pop", "Pop from a nonempty stack", NIST + "HTML/stack.html",
        "e4594914-5510-5623-8165-2b38e05b9611", "Finite abstract stack represented by a sequence with its top at the right.",
        "Decompose the stack as S ⧺ [x]. Return x and use S as the resulting stack.",
        [("precondition", "The stack is nonempty."),
         ("postcondition", "The result is the former top; the remaining entries keep their order.")],
    )
    yield specification(
        "queue-dequeue", "Dequeue from a nonempty FIFO queue", NIST + "HTML/queue.html",
        "bffef688-e885-53b8-8a5e-3b02fe1b814f", "Finite FIFO queue represented by a sequence with its front at the left.",
        "Decompose the queue as [x] ⧺ Q. Return x and use Q as the resulting queue.",
        [("precondition", "The queue is nonempty."),
         ("postcondition", "The result is the first remaining insertion; the remaining entries keep their order.")],
    )


def publish(graph, provenance):
    claims = list(finite_articles())
    specs = list(specifications())
    provenance.add((URIRef(RULE), DCTERMS.description, Literal(BOOLEAN_SCOPE, lang="en")))
    for slug, item in claims + specs:
        concept = C[slug]
        record = URIRef(item["id"])
        if (concept, RDF.type, SKOS.Concept) not in graph:
            raise ValueError(f"Missing Pass 3 scientific documentation concept: {slug}")
        include = item["kind"] == "proposition"
        provenance.add((record, DCTERMS.subject, concept))
        provenance.add((record, DCTERMS.title, Literal(item["title"], lang="en")))
        provenance.add((record, DCTERMS.description, Literal(item["scopeNote"], lang="en")))
        provenance.add((record, DCTERMS.source, URIRef(item["sourceIri"])))
        provenance.add((record, DCTERMS.type,
                        Literal("checked-finite-boolean" if include else "editorial-algorithm-variant")))
        if include:
            provenance.add((record, PROV.wasGeneratedBy, URIRef(RULE)))
            for premise in item["derivation"]["premises"]:
                witness = URIRef(premise["assertionIri"])
                provenance.add((witness, DCTERMS.description, Literal(premise["text"], lang="en")))
                provenance.add((record, PROV.wasDerivedFrom, witness))
        else:
            provenance.add((record, DCTERMS.abstract, Literal(item["text"], lang="en")))
            provenance.add((record, DCTERMS.references, URIRef(item["historicalContextIri"])))
    return {"checked_propositions": len(claims), "algorithm_specifications": len(specs),
            "formal_characterisations": len(specs) + len(claims), "inference_rules": 1,
            "checked_boolean_assignments": sum(len(a["derivation"]["premises"]) for _, a in claims)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("canonical", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    digest = checksum(args.canonical / "manifest.json")
    verify(args.canonical, digest)
    articles = [{"conceptIri": str(C[slug]), "entries": [entry]}
                for slug, entry in (*finite_articles(), *specifications())]
    write(args.output, {"profile": "curricula-scientific-article-review/v1",
                        "manifestSha256": digest, "reviewState": "editorial-candidate", "articles": articles})


if __name__ == "__main__":
    main()

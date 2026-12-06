"""Publish bounded scientific characterisations and export the J002 producer fixture."""
import argparse
import json
from pathlib import Path

from rdflib import Dataset, Literal, RDF, URIRef
from rdflib.namespace import DCTERMS, PROV

from pipeline.common import BASE, C, G, V, checksum, read, write
from pipeline.curate.finite_evidence import exhaust, expression, symbol
from pipeline.curate.relations import statement_for
from pipeline.curate.scientific_pass4 import LEDGER, live, write_statement
from pipeline.package_check import verify

ARTICLE = BASE + "article/pass4/"
FINITE = ARTICLE + "rule/finite-boolean-exhaustion-v1"
INCLUSION = ARTICLE + "rule/set-inclusion-transitivity-v1"
MATH = "https://openstax.org/books/contemporary-mathematics/pages/4-2-the-numbers-and-their-operations"
LOGIC = "https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.22.2"
RFC = "https://www.rfc-editor.org/rfc/rfc9293.html#name-header-format"
ALGORITHMS = "https://xlinux.nist.gov/dads/"
LEGACY = "https://curricula.live/knowledge/computing/record/"


def entry(slug, key, kind, title, source, scope, claim_scope, **fields):
    return {"conceptIri": str(C[slug]), "id": ARTICLE + slug + "/" + key, "kind": kind, "title": title,
            "sourceIri": source, "scopeNote": scope, "claimScope": claim_scope, "language": "en", **fields}


def conditions(pre, post, invariant=None):
    rows = [{"role": "precondition", "text": pre}, {"role": "postcondition", "text": post}]
    if invariant is not None:
        rows.append({"role": "invariant", "text": invariant})
    return rows


def static_entries():
    for row in read(LEDGER / "characterisations.json"):
        yield entry(row["concept"], row["key"], row["kind"], row["title"], row["source"], row["scope"],
                    row["claimScope"], **{key: row[key] for key in ("text", "expression", "conditions", "legacy")
                                          if key in row})
    tcp = read(LEDGER / "tcp-header-layout.json")
    occupied = set()
    for slug, offset, width, ids in tcp:
        bits = set(range(offset, offset + width))
        if not bits or width < 1 or offset < 0 or occupied.intersection(bits):
            raise ValueError(f"Inconsistent TCP fixed header: {slug}")
        occupied.update(bits)
        yield entry(slug, "rfc9293-layout", "observation", "TCP base-header layout", RFC,
                    "RFC 9293 Figure 1. Zero-based bit offsets from the start of the fixed header in network order.",
                    "scoped", text=f"Offset {offset} bits; width {width} bits.",
                    properties={"fieldOffsetBits": offset, "fieldWidthBits": width}, legacy=ids)
    if occupied != set(range(160)):
        raise ValueError("The fixed part of the RFC 9293 base header has 160 covered bit positions")


def proposition(slug, key, title, rule, source, scope, text, variables, premises, expression=None):
    fields = {"text": text, "variableDomains": variables,
              "derivation": {"status": "checked", "ruleIri": rule,
                             "ruleLabel": "Boolean truth-table exhaustion" if rule == FINITE else "Transitivity of set inclusion",
                             "premises": premises}}
    if expression is not None:
        fields["expression"] = expression
    return entry(slug, key, "proposition", title, source, scope, "conditional", **fields)


def boolean_propositions():
    p, q = map(symbol, ("p", "q"))
    neg_p, neg_q = expression("not", p), expression("not", q)
    conjunction, disjunction = expression("and", p, q), expression("or", p, q)
    equations = (
        ("logic-absorption-law", "or-absorption", "Disjunctive absorption", "p ∨ (p ∧ q) = p",
         expression("or", p, conjunction), p),
        ("logic-absorption-law", "and-absorption", "Conjunctive absorption", "p ∧ (p ∨ q) = p",
         expression("and", p, disjunction), p),
        ("logic-idempotence-law", "or-idempotence", "Disjunctive idempotence", "p ∨ p = p",
         expression("or", p, p), p),
        ("logic-idempotence-law", "and-idempotence", "Conjunctive idempotence", "p ∧ p = p",
         expression("and", p, p), p),
        ("logic-double-negation", "identity", "Double negation", "¬¬p = p", expression("not", neg_p), p),
        ("logic-exclusive-disjunction", "commutative", "Commutativity of exclusive disjunction", "p ⊕ q = q ⊕ p",
         expression("or", expression("and", p, neg_q), expression("and", neg_p, q)),
         expression("or", expression("and", q, neg_p), expression("and", neg_q, p))),
    )
    for slug, key, title, text, left, right in equations:
        claim = expression("eq", left, right)
        premises = []
        # The same two-variable search specialises to one variable when q is unused.
        unary = slug in {"logic-idempotence-law", "logic-double-negation"}
        for index, (pv, qv, result) in enumerate(exhaust(claim)):
            if unary and qv:
                continue
            assignment = f"p={str(pv).lower()}" if unary else f"p={str(pv).lower()}, q={str(qv).lower()}"
            premises.append({"assertionIri": f"{ARTICLE}{slug}/{key}/row/{index}",
                             "text": f"For {assignment}, both expressions evaluate to {str(result).lower()}."})
        domain = {"p": ["false", "true"]}
        if not unary:
            domain["q"] = ["false", "true"]
        yield proposition(slug, key, title, FINITE, LOGIC, "Classical two-valued Boolean semantics.",
                          text, domain, premises, claim)


def inclusion_proposition(chain, graph):
    source, target = chain[0], chain[-1]
    if len(chain) < 3 or len(chain) != len(set(chain)):
        raise ValueError(f"Expected a non-circular chain with a stated intermediate set: {chain}")
    terms = read(LEDGER / "number-sets.json")
    if set(chain) - terms.keys():
        raise ValueError("Only the four named number sets are in scope")
    premises = []
    for left, right in zip(chain, chain[1:]):
        triple = C[left], V.includedIn, C[right]
        if triple not in graph:
            raise ValueError(f"No recorded direct set-inclusion premise: {left} / {right}")
        premises.append({"assertionIri": str(statement_for(triple)),
                         "text": f"{terms[left]} is included in {terms[right]}."})
    return proposition(source, f"included-in-{target}", "Transitive number-set inclusion", INCLUSION, MATH,
                       "Ordinary embeddings of number sets via their common arithmetic values.",
                       f"Every member of {terms[source]} belongs to {terms[target]}.",
                       {"x": str(C[source]), "targetSet": str(C[target]), "chain": [str(C[item]) for item in chain]},
                       premises)


def records(graph):
    yield from static_entries()
    yield from boolean_propositions()
    for chain in (("number-naturals", "number-integers", "number-rationals"),
                  ("number-integers", "number-rationals", "number-reals"),
                  ("number-naturals", "number-integers", "number-rationals", "number-reals")):
        yield inclusion_proposition(chain, graph)


def json_literal(value):
    return Literal(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")), datatype=RDF.JSON)


def publish(graph, provenance):
    provenance.add((URIRef(FINITE), DCTERMS.description, Literal("Evaluate both sides over every assignment in the Boolean domains.")))
    provenance.add((URIRef(INCLUSION), DCTERMS.description, Literal(
        "For arbitrary x, compose successive implications x∈A implies x∈B for supplied, asserted set-inclusion premises.")))
    return publish_entries(graph, provenance, records(graph), witness_rules={FINITE}, rule_count=2)


def publish_entries(graph, provenance, entries, *, witness_rules, rule_count):
    added, propositions, sources = set(), 0, set()
    for item in entries:
        concept, record = URIRef(item["conceptIri"]), URIRef(item["id"])
        if not live(graph, concept) or item["id"] in added:
            raise ValueError(f"Unknown concept or duplicate scientific record: {item['id']}")
        added.add(item["id"])
        triple = concept, V.hasScientificCharacterisation, record
        statement = write_statement(provenance, triple, item["sourceIri"], record)
        provenance.add(triple)
        provenance.add((statement, DCTERMS.identifier, Literal(item["title"])))
        provenance.add((record, DCTERMS.subject, concept))
        provenance.add((record, DCTERMS.title, Literal(item["title"], lang="en")))
        provenance.add((record, DCTERMS.type, Literal(item["kind"])))
        provenance.add((record, DCTERMS.description, Literal(item["scopeNote"], lang="en")))
        provenance.add((record, DCTERMS.source, URIRef(item["sourceIri"])))
        provenance.add((record, V.scientificArticleEntry, json_literal(item | {"reviewState": "editorial-candidate"})))
        for historical in item.get("legacy", []):
            provenance.add((record, DCTERMS.references, URIRef(LEGACY + historical)))
            sources.add(historical)
        if item["kind"] == "proposition":
            propositions += 1
            derivation = item["derivation"]
            provenance.add((record, PROV.wasGeneratedBy, URIRef(derivation["ruleIri"])))
            for premise in derivation["premises"]:
                witness = URIRef(premise["assertionIri"])
                if derivation["ruleIri"] in witness_rules:
                    provenance.add((witness, DCTERMS.description, Literal(premise["text"], lang="en")))
                elif (witness, RDF.type, RDF.Statement) not in provenance:
                    raise ValueError(f"Unresolved set-inclusion provenance: {witness}")
                provenance.add((record, PROV.wasDerivedFrom, witness))
    return {"records": len(added), "checked_propositions": propositions,
            "inference_rules": rule_count, "legacy_formal_records_referenced": len(sources)}


def export(canonical, output, *, fixture_topics=("tcp-source-port", "tree-root", "algorithm-prefix-sum",
                                    "number-naturals", "logic-absorption-law")):
    digest = checksum(canonical / "manifest.json")
    verify(canonical, digest)
    data = Dataset()
    data.parse(canonical / "formal-sciences.nq", format="nquads")
    grouped = {}
    for _, value in data.graph(G.provenance).subject_objects(V.scientificArticleEntry):
        item = json.loads(str(value))
        concept = item.pop("conceptIri")
        grouped.setdefault(concept, []).append(item)
    articles = [{"conceptIri": concept, "manifestSha256": digest,
                 "entries": sorted(items, key=lambda elem: elem["id"])}
                for concept, items in sorted(grouped.items())]
    write(output / "article-candidates.json", {"profile": "curricula-scientific-article-review/v1",
                                              "manifestSha256": digest, "articles": articles})
    by_concept = {line["conceptIri"]: line for line in articles}
    # This synthetic review transition is a J002 test fixture only, never production metadata.
    fixture = {"note": "Fixture-only review marks. The candidate RDF records remain editorial-candidate.",
               "cases": []}
    for topic in fixture_topics:
        article = by_concept[str(C[topic])]
        entries = []
        for raw in article["entries"]:
            item = {key: value for key, value in raw.items() if key not in {"legacy", "properties", "variableDomains"}}
            entries.append(item | {"reviewState": "published-reviewed"})
        fixture["cases"].append({"slug": topic, "manifestSha256": digest, "scientificArticle":
                                 article | {"profile": "curricula-scientific-article/v1", "entries": entries}})
    write(output / "java-article-fixtures.json", fixture)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("canonical", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    export(args.canonical, args.output)


if __name__ == "__main__":
    main()

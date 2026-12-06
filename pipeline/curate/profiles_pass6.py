"""Publish original school articles and curriculum-scoped context."""
from collections import Counter
import json
from urllib.parse import urlsplit

from rdflib import Literal, RDF, URIRef
from rdflib.namespace import DCTERMS, PROV

from pipeline.common import BASE, C, ROOT, V, read
from pipeline.curate.curriculum import EDUCATION, source_records
from pipeline.curate.profiles_pass4 import publish_entries
from pipeline.curate.profiles_pass5 import make_entry
from pipeline.curate.scientific_pass4 import live, write_statement

DATA = ROOT / "reviews/approved/pass6"
ARTICLE = BASE + "article/pass6/"
RULE = ARTICLE + "rule/unsigned-column-addition-v1"


def entries():
    expressions = read(DATA / "expressions.json")
    legacy = read(DATA / "lineage.json")
    for line in (DATA / "articles.txt").read_text().splitlines():
        if line.startswith("# source "):
            source = line.removeprefix("# source ")
        elif line:
            slug, kind, title, scope, text = line.split("|", 4)
            content, *conditions = text.split(" || ")
            item = make_entry(slug, "school", kind, title, source, scope,
                              {"observation": "scoped", "definition": "descriptive",
                               "specification": "algorithm-variant"}[kind], text=content)
            item["id"] = ARTICLE + slug + "/school"
            if conditions:
                item["conditions"] = [{"role": role, "text": value}
                                      for role, value in zip(("precondition", "postcondition", "invariant"),
                                                             conditions, strict=True)]
            if slug in legacy:
                item["legacy"] = legacy.pop(slug)
            if slug in expressions:
                item["expression"] = expressions.pop(slug)
            yield item
    if legacy:
        raise ValueError(f"Unmatched historical references: {sorted(legacy)}")
    if expressions:
        raise ValueError(f"Unmatched mathematical expressions: {sorted(expressions)}")

    for carry in (0, 1):
        for a in (0, 1):
            for b in (0, 1):
                total = a + b + carry
                low = a ^ b ^ carry
                high = (a & b) | (carry & (a ^ b))
                if 2 * high + low != total or high not in (0, 1) or low not in (0, 1):
                    raise ValueError("Invalid binary column decomposition")
    witness = RULE + "/all-eight-inputs"
    yield {
        "id": ARTICLE + "binary-addition/column-rule", "conceptIri": str(C["binary-addition"]),
        "kind": "proposition", "title": "A full adder preserves the column total",
        "sourceIri": "https://www.nand2tetris.org/project02", "claimScope": "conditional",
        "scopeNote": "One column of base-two addition with two operand bits and one input carry bit.",
        "text": "If a, b and c are bits, the sum bit and carry bit represent a + b + c with weights 1 and 2. This check covers the eight triples of bits.",
        "variableDomains": {"a": [0, 1], "b": [0, 1], "c": [0, 1]},
        "derivation": {"status": "checked", "ruleIri": RULE, "ruleLabel": "Exhaustion of single-column bit inputs",
                       "premises": [{"assertionIri": witness,
                                     "text": "For each bit triple, compute the XOR sum bit and the carry from the gate equations, then check twice the carry plus the sum bit against the input total."}]},
    }


def publish(graph, provenance):
    provenance.add((URIRef(RULE), DCTERMS.description, Literal(
        "Evaluate eight bit triples and verify quotient and remainder reconstruction of the column total.")))
    stats = publish_entries(graph, provenance, entries(), witness_rules={RULE}, rule_count=1)
    sources = source_records()
    counts = Counter()
    for item in read(DATA / "curriculum.json"):
        slug, source_id, section_id, kind, rationale = item
        source = sources[source_id]
        section = source["sections"][section_id]
        page = section.get("publication_page", section["pdf_page"])
        locator = URIRef(f"{BASE}curriculum/{source_id}/{section_id}")
        subject = C[slug]
        if not live(graph, subject) or (locator, RDF.type, PROV.Entity) not in provenance:
            raise ValueError(f"Invalid school evidence context: {item}")
        if kind == "placement":
            target, predicate = locator, EDUCATION.curriculumMapping
            ident = provenance.value(locator, DCTERMS.description)
            relation_type = "curriculum-placement"
        else:
            target, predicate = C[kind], EDUCATION.recommendedLearningContext
            if subject == target or not live(graph, target):
                raise ValueError(f"Invalid learning progression: {item}")
            ident = Literal(rationale)
            relation_type = "recommended-learning-progression"
        quote_free_source = f'{source["url"]}#page={page}'
        triple = subject, predicate, target
        statement = write_statement(provenance, triple, quote_free_source, locator)
        if provenance.value(statement, DCTERMS.type) is not None:
            raise ValueError(f"Duplicate curriculum statement: {item}")
        provenance.add((statement, DCTERMS.identifier, ident))
        provenance.add((statement, DCTERMS.type, Literal(relation_type)))
        provenance.add((statement, DCTERMS.description, Literal(rationale, lang="en")))
        counts[relation_type] += 1
        counts[source_id] += 1
    links = set()
    for lhs, rhs, reference, reason in read(DATA / "connections.json"):
        s, o = C[lhs], C[rhs]
        if s == o or (s, o) in links or not live(graph, s) or not live(graph, o):
            raise ValueError(f"Invalid school cross-reference: {lhs}/{rhs}")
        if urlsplit(reference).scheme != "https":
            raise ValueError(f"Unpinned reference: {reference}")
        links.add((s, o))
        triple = s, V.scientificArticleCrossReference, o
        provenance.add(triple)
        statement = write_statement(provenance, triple, reference, URIRef(ARTICLE + "cross-references"))
        provenance.add((statement, DCTERMS.description, Literal(reason, lang="en")))
        provenance.add((statement, DCTERMS.identifier, Literal(reason, lang="en")))
    aliases = 0
    protected = set(read(DATA / "protected.json"))
    for slug, wording, reference in read(DATA / "aliases.json"):
        subject = C[slug]
        if slug in protected or not live(graph, subject):
            raise ValueError(f"Cannot change protected or missing canonical concept {slug}")
        from rdflib import SKOS
        name = Literal(wording, lang="ro")
        triple = subject, SKOS.altLabel, name
        if triple in graph or (subject, SKOS.prefLabel, name) in graph:
            raise ValueError(f"Duplicate Romanian alias: {slug}")
        graph.add(triple)
        write_statement(provenance, triple, reference, URIRef(ARTICLE + "terminology"))
        aliases += 1
    return stats | {"curriculum": dict(counts), "cross_references": len(links), "romanian_aliases": aliases}

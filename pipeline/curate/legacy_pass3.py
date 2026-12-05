"""Publish only the explicit Pass 3 editorial decisions and their provenance."""
import csv
from collections import Counter
import re

from rdflib import Literal, OWL, RDF, RDFS, SKOS, URIRef
from rdflib.namespace import DCTERMS, PROV

from pipeline.common import BASE, C, D, ROOT, V, read
from pipeline.curate.curriculum import source_records
from pipeline.curate.relations import statement_for
from pipeline.normalize import label_key

LEDGER = ROOT / "reviews/approved/pass3"
HISTORICAL = URIRef("https://github.com/curricula-live/ontology/tree/96430f353424cf7391371b593bab71a12184dac7")
PREDICATES = {
    "specializes": "A scientific type or scheme that satisfies the defining conditions of a broader scientific type or scheme.",
    "hasConstituentType": "A structure or message includes a constituent of the indicated type under the stated model.",
    "introducesEntityType": "A construct introduces a named entity of the indicated type.",
    "canTarget": "A construct or operation admits a target of the indicated type in some supported context.",
    "handlesCondition": "A method addresses the indicated situation under its stated scope.",
    "canDescribe": "A specification can describe an instance of the indicated type.",
    "implementsBooleanOperation": "A circuit component realizes the indicated Boolean operation.",
    "canGuide": "A policy principle can guide the indicated decision procedure.",
    "canServeAs": "A function or structure is applicable in the indicated role in some specified models.",
    "interpretedIn": "A written numeral is interpreted under the conventions of the indicated numeral system.",
    "canProduce": "An operation can produce a value of the indicated representation type.",
}
ALLOWED = {*PREDICATES, "uses", "represents", "supportsOperation"}
BASELINE_RELATION_SOURCES = {
    ("program-assignment", "canTarget", "program-variable"): "https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.26",
    ("dynamic-array", "specializes", "array-data-structure"): "https://xlinux.nist.gov/dads/",
}


def rows(name):
    with (LEDGER / (name + ".tsv")).open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream, delimiter="\t"))


def publish(graph, provenance):
    decision = read(LEDGER / "identities.json")
    references = {item["id"]: URIRef(item["source"]) for item in rows("references")}
    bibliography = {item["anchor"]: URIRef(item["source"]) for item in rows("bibliography")}
    authored = {item["id"]: item for item in rows("concepts")}
    if len(authored) != len(rows("concepts")) or set(authored) != set(decision["targets"]):
        raise ValueError("Pass 3 decisions and authored records differ")
    editorial = URIRef(BASE + "module/pass3/independent-editorial")
    provenance.add((editorial, RDF.type, PROV.Entity))
    provenance.add((editorial, DCTERMS.description, Literal(
        "Independent Curricula editorial formulation. Candidate for scientific review.", lang="en")))
    index = {(str(label.language), label_key(str(label)), str(graph.value(node, SKOS.inScheme))): node
             for node, label in graph.subject_objects(SKOS.prefLabel)}
    metrics = Counter()
    by_subject = Counter()
    source_for = {}

    def add(triple, source):
        if triple in graph:
            return False
        graph.add(triple)
        statement = statement_for(triple)
        for predicate, value in ((RDF.type, RDF.Statement), (RDF.subject, triple[0]),
                                 (RDF.predicate, triple[1]), (RDF.object, triple[2]),
                                 (DCTERMS.source, source), (PROV.wasDerivedFrom, editorial)):
            provenance.add((statement, predicate, value))
        return True

    def live(node):
        return ((node, RDF.type, SKOS.Concept) in graph
                and (node, OWL.deprecated, Literal(True)) not in graph)

    for slug, item in authored.items():
        record = decision["targets"][slug]
        target = C[record["target"]]
        source = references.get(slug, bibliography[item["anchor"]])
        source_for[target] = source
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", slug) or not item["definition"].strip():
            raise ValueError(f"Invalid Pass 3 concept: {slug}")
        if record["new"]:
            parent = C[item["anchor"]]
            scheme = graph.value(parent, SKOS.inScheme)
            if live(target) or not live(parent) or scheme not in {D["computer-science"], D.mathematics, D.logic, D.statistics}:
                raise ValueError(f"Pass 3 collision or unknown parent: {slug}")
            for lang in ("en", "ro"):
                key = (lang, label_key(item[lang]), str(scheme))
                if key in index:
                    raise ValueError(f"Pass 3 preferred-label collision: {slug} with {index[key]}")
                index[key] = target
                add((target, SKOS.prefLabel, Literal(item[lang], lang=lang)), source)
            for predicate, value in ((RDF.type, SKOS.Concept), (SKOS.inScheme, scheme), (SKOS.broader, parent)):
                add((target, predicate, value), source)
            provenance.add((target, PROV.wasDerivedFrom, editorial))
            metrics["new_legacy_concepts" if item["legacy"] else "new_independent_concepts"] += 1
            by_subject[item["anchor"]] += 1
        elif not live(target):
            raise ValueError(f"Pass 3 enrichment target unavailable: {target}")

        changed = False
        if record["definition"]:
            if graph.value(target, SKOS.definition) is not None:
                raise ValueError(f"Pass 3 would replace an existing definition: {target}")
            changed |= add((target, SKOS.definition, Literal(item["definition"], lang="en")), source)
            metrics["definitions_added"] += 1
        if record["romanian_alias"]:
            changed |= add((target, SKOS.altLabel, Literal(item["ro"], lang="ro")), source)
            metrics["romanian_aliases_added"] += 1
        if changed and not record["new"]:
            metrics["existing_concepts_enriched"] += 1

    sources = source_records()
    for locator in rows("education"):
        slug, source_id, section_id = (locator[field] for field in ("concept", "source", "section"))
        source = sources[source_id]
        section = source["sections"][section_id]
        target = C[decision["targets"][slug]["target"]]
        context = URIRef(f"{BASE}curriculum/{source_id}/{section_id}")
        if (context, RDF.type, PROV.Entity) not in provenance:
            raise ValueError(f"Missing checked educational context: {context}")
        # A vocabulary discovery citation carries no curricular placement or equivalence claim.
        evidence = URIRef(f"{BASE}module/pass3/educational-vocabulary/{slug}/{source_id}/{section_id}")
        page = section.get("publication_page", section["pdf_page"])
        for predicate, value in ((RDF.type, PROV.Entity), (DCTERMS.subject, target),
                                 (DCTERMS.type, Literal("vocabulary-discovery")),
                                 (DCTERMS.source, URIRef(f'{source["url"]}#page={page}')),
                                 (PROV.wasDerivedFrom, context)):
            provenance.add((evidence, predicate, value))
        metrics["educational_vocabulary_citations"] += 1
        if not authored[slug]["legacy"] and decision["targets"][slug]["new"]:
            metrics["new_educational_concepts"] += 1

    for legacy, record in decision["legacy"].items():
        target = C[record["target"]]
        if not live(target) or not legacy.startswith("https://curricula.live/knowledge/computing/concept/"):
            raise ValueError(f"Invalid historical correspondence: {legacy}")
        # A migration correspondence is documentary provenance, not a universal equivalence.
        provenance.add((target, DCTERMS.source, URIRef(legacy)))
    provenance.add((editorial, PROV.hadPrimarySource, HISTORICAL))

    for name, description in PREDICATES.items():
        for predicate, obj in ((RDF.type, RDF.Property), (RDFS.label, Literal(name, lang="en")),
                               (RDFS.comment, Literal(description, lang="en")),
                               (RDFS.domain, SKOS.Concept), (RDFS.range, SKOS.Concept)):
            graph.add((V[name], predicate, obj))
    for row in rows("relations"):
        s, p, o = (row[key] for key in ("subject", "predicate", "object"))
        left = C[decision["targets"].get(s, {}).get("target", s)]
        right = C[decision["targets"].get(o, {}).get("target", o)]
        if p not in ALLOWED or left == right or not live(left) or not live(right):
            raise ValueError(f"Invalid Pass 3 scientific relation: {row}")
        source = source_for.get(left) or source_for.get(right)
        if (s, p, o) in BASELINE_RELATION_SOURCES:
            source = URIRef(BASELINE_RELATION_SOURCES[s, p, o])
        if source is None or not add((left, V[p], right), source):
            raise ValueError(f"Duplicate or unsupported Pass 3 scientific relation: {row}")
        metrics["scientific_relations_added"] += 1
    return dict(metrics) | {"concepts_by_placement": dict(sorted(by_subject.items())),
                            "legacy_correspondences": len(decision["legacy"])}

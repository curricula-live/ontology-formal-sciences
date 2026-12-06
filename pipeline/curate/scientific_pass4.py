"""Publish original scientific definitions and explicitly scoped Pass 4 relations."""
from collections import Counter
import csv
import re
from urllib.parse import urlsplit

from rdflib import Literal, OWL, RDF, RDFS, SKOS, URIRef
from rdflib.namespace import DCTERMS, PROV

from pipeline.common import BASE, C, ROOT, V, read
from pipeline.curate.legacy_pass3 import ALLOWED
from pipeline.curate.relations import statement_for
from pipeline.normalize import label_key

LEDGER = ROOT / "reviews/approved/pass4"
EDITORIAL = URIRef(BASE + "module/pass4/scientific-editorial")
PREDICATES = {
    "includedIn": "Every member of the subject mathematical set belongs to the target set under the specified conventional inclusion.",
    "hasOperandType": "The indicated operation accepts an operand of the specified mathematical or computational type in the documented scope.",
    "hasScientificCharacterisation": "Links a concept to a bounded scientific documentation record with its own scope and evidence status.",
}
OTHER_RELATIONS = {"implementsAlgorithm", "hasInputStructure", "hasProperty", "appliesToModel", "solves"}


def batch_records(directory=LEDGER):
    entries = {}
    for path in sorted((directory / "batches").glob("*.txt")):
        context = {}
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
            if line.startswith(("# source: ", "# anchor: ")):
                key, value = line[2:].split(": ", 1)
                context[key] = value
            elif line and not line.startswith("#"):
                row = next(csv.reader([line], delimiter="|", quoting=csv.QUOTE_NONE))
                if len(row) != 6 or not all(row[i] for i in (0, 1, 2, 3, 4)):
                    raise ValueError(f"{path.name}:{number}: expected six fields")
                slug, legacy, en, ro, definition, relations = row
                if slug in entries or not re.fullmatch(r"[a-z0-9][a-z0-9-]*", slug):
                    raise ValueError(f"{path.name}:{number}: duplicate or invalid slug {slug}")
                source = urlsplit(context["source"])
                if source.scheme != "https" or not source.hostname:
                    raise ValueError(f"{path.name}:{number}: missing HTTPS origin")
                entries[slug] = {"legacy": legacy, "en": en, "ro": ro, "definition": definition,
                                 "relations": [x.split(">", 1) for x in relations.split("+") if x],
                                 "anchor": context["anchor"], "source": context["source"],
                                 "batch": path.stem}
    return entries


def write_statement(provenance, triple, source, derivation=EDITORIAL):
    statement = statement_for(triple)
    for predicate, value in ((RDF.type, RDF.Statement), (RDF.subject, triple[0]), (RDF.predicate, triple[1]),
                             (RDF.object, triple[2]), (DCTERMS.source, URIRef(source)),
                             (PROV.wasDerivedFrom, derivation)):
        provenance.add((statement, predicate, value))
    return statement


def live(graph, node):
    return ((node, RDF.type, SKOS.Concept) in graph
            and (node, OWL.deprecated, Literal(True)) not in graph)


def publish(graph, provenance, *, directory=LEDGER, editorial=EDITORIAL, declare_vocabulary=True):
    decisions = read(directory / "publication.json")
    records = batch_records(directory)
    if set(decisions["concepts"]) != set(records):
        raise ValueError("Pass 4 identity review roster does not match the editorial batch")
    provenance.add((editorial, RDF.type, PROV.Entity))
    provenance.add((editorial, DCTERMS.description, Literal(
        "Independent scientific editorial formulation. Source references identify supporting context.", lang="en")))
    metrics = Counter()
    groups = Counter()
    scientific = Counter()
    for term, description in (PREDICATES.items() if declare_vocabulary else ()):
        for predicate, value in ((RDF.type, RDF.Property), (RDFS.label, Literal(term, lang="en")),
                                 (RDFS.comment, Literal(description, lang="en"))):
            graph.add((V[term], predicate, value))
    for slug, row in records.items():
        decision = decisions["concepts"][slug]
        target = C[decision["target"]]
        parent = C[decision["anchor"]]
        if decision["new"]:
            scheme = graph.value(parent, SKOS.inScheme)
            if live(graph, target) or not live(graph, parent) or scheme is None:
                raise ValueError(f"Stale Pass 4 concept admission {slug}: {parent}")
            for triple in ((target, RDF.type, SKOS.Concept), (target, SKOS.inScheme, scheme),
                           (target, SKOS.broader, parent),
                           (target, SKOS.prefLabel, Literal(row["en"], lang="en")),
                           (target, SKOS.prefLabel, Literal(row["ro"], lang="ro"))):
                graph.add(triple)
                write_statement(provenance, triple, row["source"], editorial)
            provenance.add((target, PROV.wasDerivedFrom, editorial))
            metrics["new_concepts"] += 1
            groups[row["batch"]] += 1
        if not live(graph, target):
            raise ValueError(f"Unavailable canonical identity: {target}")
        if decision["definition"]:
            triple = target, SKOS.definition, Literal(row["definition"], lang="en")
            if graph.value(target, SKOS.definition) is not None:
                raise ValueError(f"Pass 4 definition would replace existing content: {target}")
            graph.add(triple)
            write_statement(provenance, triple, row["source"], editorial)
            metrics["definitions_added"] += 1
        if decision["romanian_alias"]:
            triple = target, SKOS.altLabel, Literal(row["ro"], lang="ro")
            graph.add(triple)
            write_statement(provenance, triple, row["source"], editorial)
            metrics["romanian_aliases_added"] += 1
    for target, iri in decisions["crosswalks"]:
        if not live(graph, C[target]):
            raise ValueError(f"Unresolved Pass 4 crosswalk: {target}")
        provenance.add((C[target], DCTERMS.source, URIRef(iri)))
    metrics["legacy_crosswalks_added"] = len(decisions["crosswalks"])
    for decision in decisions["relations"]:
        source, predicate, target, reference = (decision[field] for field in ("subject", "predicate", "object", "source"))
        triple = C[source], V[predicate], C[target]
        if (predicate not in ALLOWED | PREDICATES.keys() | OTHER_RELATIONS or predicate == "hasScientificCharacterisation"
                or source == target or triple in graph or not live(graph, triple[0]) or not live(graph, triple[2])):
            raise ValueError(f"Invalid Pass 4 scientific assertion {decision}")
        graph.add(triple)
        write_statement(provenance, triple, reference, editorial)
        scientific[predicate] += 1
    for iri, (source, predicate, target) in decisions["historical_connections"].items():
        triple = C[source], V[predicate], C[target]
        if triple not in graph:
            raise ValueError(f"Missing reexpressed historical relationship: {iri}")
        provenance.add((statement_for(triple), DCTERMS.references, URIRef(iri)))
    metrics["historical_connection_references"] = len(decisions["historical_connections"])
    return dict(metrics) | {"by_batch": dict(groups), "typed_relations": dict(scientific)}

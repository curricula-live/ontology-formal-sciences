"""Explicit editorial decisions backed by declarations from the native catalog."""
import argparse
from collections import Counter
from contextlib import ExitStack, closing
import re
import sqlite3

from rdflib import Literal, RDF, SKOS, URIRef
from rdflib.namespace import DCTERMS, PROV

from pipeline.common import BASE, C, D, ROOT, V, checksum, read, write
from pipeline.curate.revisions import archive
from pipeline.formal import SOURCES, digest_text, revision_id

DECISIONS = ROOT / "formal/semantic-expansion.json"
EVIDENCE = ROOT / "formal/semantic-evidence.json"
ROLES = {"definition", "implementation", "property", "correctness", "alternative", "related"}
RELATIONS = {"skos:related", "uses", "hasProperty", "guarantees", "requiresPremise", "recognizesExactly",
             "computes", "implementsAlgorithm", "solves", "supportsOperation", "requiresAssumption"}


def label_key(label):
    return " ".join(re.findall(r"[^\W_]+", str(label).casefold()))


def decision_references(ledger):
    return {tuple(row["ref"]) for section in ("concepts", "alignments", "relationships")
            for row in ledger[section]}


def source_location(pin, source, revision, module):
    if pin["system"] == "Rocq":
        relative = "theories/" + module.removeprefix("Undecidability.").replace(".", "/") + ".v"
    else:
        prefix = "src/" if source in {"lean-core", "lean-std"} else ""
        relative = pin.get("source_file", prefix + module.replace(".", "/") + ".lean")
    return f"{pin['repository']}/blob/{revision}/{relative}"


def seal(corpus, destination=EVIDENCE, supplements=()):
    from pipeline.formal_partitions import generation_path

    generation = generation_path(corpus)
    extra = [generation_path(path) for path in supplements]
    ledger = read(DECISIONS)
    pins = read(SOURCES)["sources"]
    declarations = []
    with ExitStack() as stack:
        catalogs = [stack.enter_context(closing(sqlite3.connect(
            path.joinpath("catalog.sqlite3").as_uri() + "?mode=ro", uri=True))) for path in [generation, *extra]]
        for source, name in sorted(decision_references(ledger)):
            pin = pins[source]
            revision = pin["revision"]
            records = {result for db in catalogs if (result := db.execute("""
                SELECT module,kind,statement,fingerprint FROM declarations
                WHERE source=? AND revision=? AND name=? AND private=0 AND internal=0
            """, (source, revision, name)).fetchone()) is not None}
            if not records:
                raise ValueError(f"Public pinned declaration unavailable: {source}/{name}")
            if len(records) != 1:
                raise ValueError(f"Conflicting pinned catalogs for {source}/{name}")
            module, kind, statement, fingerprint = records.pop()
            declarations.append(dict(source=source, revision=revision, name=name, module=module,
                                     kind=kind, statement=statement, fingerprint=fingerprint,
                                     url=source_location(pin, source, revision, module)))
    write(destination, {"generation": generation.name, "supplemental_generations": [p.name for p in extra],
                        "decisions_sha256": checksum(DECISIONS),
                        "declarations": declarations})


def load():
    ledger, evidence = read(DECISIONS), read(EVIDENCE)
    if evidence["decisions_sha256"] != checksum(DECISIONS):
        raise ValueError("Semantic evidence was sealed for a different decision ledger")
    pins = read(SOURCES)["sources"]
    records = {}
    for row in evidence["declarations"]:
        key = row["source"], row["name"]
        if key in records or pins[key[0]]["revision"] != row["revision"]:
            raise ValueError(f"Duplicate or stale formal evidence: {key}")
        if digest_text(row["statement"]) != row["fingerprint"] or not row["statement"].strip():
            raise ValueError(f"Missing formal statement fingerprint or text: {key}")
        records[key] = row
    if set(records) != decision_references(ledger):
        raise ValueError("Formal evidence and decision references disagree")
    return ledger, records


def formal_alignments():
    ledger, records = load()
    seen = set()
    concepts = [dict(row, concept=row["id"], role=row["alignment"], state="reviewed")
                for row in ledger["concepts"]]
    for row in [*concepts, *ledger["alignments"]]:
        source, name = row["ref"]
        key = row["concept"], source, name
        if (key in seen or row["role"] not in ROLES or row["state"] not in
                {"reviewed", "candidate", "rejected"} or not row["rationale"].strip()):
            raise ValueError(f"Invalid formal alignment decision: {key}")
        seen.add(key)
        evidence = records[source, name]
        yield {field: row[field] for field in ("concept", "role", "state", "rationale")} | {
            "source": source, "name": name, "revision": evidence["revision"],
            "fingerprint": evidence["fingerprint"], "id": "semantic-expansion:" + "/".join(key),
        }


def witness(provenance, row, systems):
    identifier = URIRef(revision_id(row["source"], row["revision"], row["name"]))
    provenance.add((identifier, RDF.type, PROV.Entity))
    provenance.add((identifier, PROV.hadPrimarySource, URIRef(row["url"])))
    provenance.add((identifier, DCTERMS.isPartOf, URIRef(BASE + "source/" + row["source"])))
    system = systems[row["source"]]
    provenance.add((identifier, DCTERMS.type, Literal(f"{system} declaration at pinned revision")))
    provenance.add((identifier, DCTERMS.identifier, Literal(row["fingerprint"])))
    return identifier


def apply(graph, provenance):
    ledger, evidence = load()
    systems = {source: pin["system"].removesuffix(" 4") for source, pin in read(SOURCES)["sources"].items()}
    alignments = list(formal_alignments())
    roles, disciplines = [], Counter()
    labels = {label_key(label) for predicate in (SKOS.prefLabel, SKOS.altLabel)
              for label in graph.objects(None, predicate) if label.language in {None, "en"}}
    for row in ledger["concepts"]:
        subject, parent, scheme = C[row["id"]], C[row["parent"]], D[row["domain"]]
        names = [row["label"], *row.get("aliases", [])]
        keys = {label_key(name) for name in names}
        if (subject in graph.all_nodes() or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", row["id"])
                or keys & labels or "" in keys or len(keys) != len(names)
                or (parent, SKOS.inScheme, scheme) not in graph or not row["definition"].strip()):
            raise ValueError(f"Duplicate concept, invalid definition or out-of-scheme parent: {row['id']}")
        labels.update(keys)
        for predicate, obj in ((RDF.type, SKOS.Concept), (SKOS.inScheme, scheme),
                               (SKOS.broader, parent), (SKOS.prefLabel, Literal(names[0], lang="en")),
                               (SKOS.definition, Literal(row["definition"], lang="en"))):
            graph.add((subject, predicate, obj))
        for alias in names[1:]:
            graph.add((subject, SKOS.altLabel, Literal(alias, lang="en")))
        module = URIRef(BASE + "module/" + row["domain"] + "/formal/semantic-expansion.json")
        provenance.add((module, RDF.type, PROV.Entity))
        provenance.add((module, DCTERMS.identifier, Literal(checksum(DECISIONS))))
        provenance.add((subject, PROV.wasDerivedFrom, module))
        provenance.add((subject, PROV.wasDerivedFrom, witness(provenance, evidence[tuple(row["ref"])], systems)))
        roles.append({"subject": row["id"], "roles": [row["role"]], "definition": row["definition"],
                      "rationale": row["rationale"]})
        disciplines[row["domain"]] += 1
    for row in ledger["relationships"]:
        s, p, o = row["statement"]
        triple = C[s], SKOS.related if p == "skos:related" else V[p], C[o]
        if (p not in RELATIONS or triple in graph or s == o or not row["scope"].strip()
                or (C[s], RDF.type, SKOS.Concept) not in graph or (C[o], RDF.type, SKOS.Concept) not in graph):
            raise ValueError(f"Invalid scientific relationship: {triple}")
        graph.add(triple)
        statement = archive(provenance, triple)
        source = evidence[tuple(row["ref"])]
        provenance.add((statement, PROV.wasDerivedFrom, witness(provenance, source, systems)))
        provenance.add((statement, DCTERMS.source, URIRef(source["url"])))
        provenance.add((statement, DCTERMS.description, Literal(row["scope"], lang="en")))
    active = {row["id"] for row in ledger["concepts"]}
    for row in alignments:
        if (C[row["concept"]], RDF.type, SKOS.Concept) not in graph:
            raise ValueError(f"Missing alignment endpoint: {row['concept']}")
    return roles, {"new_concepts": dict(disciplines), "relationships": len(ledger["relationships"]),
                   "existing_concepts_enriched": len({r["concept"] for r in alignments
                                                      if r["state"] == "reviewed" and r["concept"] not in active}),
                   "alignment_decisions": dict(Counter(r["state"] for r in alignments)),
                   "evidence_generation": read(EVIDENCE)["generation"],
                   "supplemental_evidence_generations": read(EVIDENCE).get("supplemental_generations", []),
                   "decisions_sha256": checksum(DECISIONS), "evidence_sha256": checksum(EVIDENCE)}


if __name__ == "__main__":
    from pathlib import Path

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus", type=Path)
    parser.add_argument("--supplement", action="append", type=Path, default=[])
    parser.add_argument("--output", type=Path, default=EVIDENCE)
    args = parser.parse_args()
    seal(args.corpus.absolute(), args.output, [path.absolute() for path in args.supplement])

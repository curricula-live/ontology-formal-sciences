"""Verify the pre-university publication against the pinned public RC6 package."""
import argparse
from collections import Counter, defaultdict
from graphlib import TopologicalSorter
from pathlib import Path
from unicodedata import normalize

from rdflib import Dataset, RDF, SKOS
from rdflib.namespace import DCTERMS, PROV

from pipeline.common import BASE, C, G, read, write
from pipeline.curate.preuniversity import LEDGER
from pipeline.package_check import verify

RC6_MANIFEST = "d477f0c4f2401d8ddfba21f12f29e204f172cc2a42b72b72a25b8b817b9af13d"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verify_delta(baseline, candidate):
    old_counts = verify(baseline, RC6_MANIFEST)
    new_counts = verify(candidate)
    old, new = Dataset(), Dataset()
    old.parse(baseline / "formal-sciences.nq", format="nquads")
    new.parse(candidate / "formal-sciences.nq", format="nquads")
    old_quads, new_quads = set(old.quads()), set(new.quads())
    require(old_quads <= new_quads, "RC6 quads were removed")
    added = new_quads - old_quads
    old_graph, graph = old.graph(G.asserted), new.graph(G.asserted)
    new_concepts = set(graph.subjects(RDF.type, SKOS.Concept)) - set(old_graph.subjects(RDF.type, SKOS.Concept))
    ledger = read(LEDGER)
    require(new_concepts == {C[row["id"]] for row in ledger["concepts"]}, "New concept IDs differ from ledger")
    redirects = set(graph.subject_objects(DCTERMS.isReplacedBy))
    require(redirects == set(old_graph.subject_objects(DCTERMS.isReplacedBy)), "RC6 redirects changed")
    TopologicalSorter({concept: set(graph.objects(concept, SKOS.broader))
                       for concept in graph.subjects(RDF.type, SKOS.Concept)}).prepare()

    index = defaultdict(set)
    for concept, label in graph.subject_objects(SKOS.prefLabel):
        normalized = " ".join(normalize("NFKC", str(label)).casefold().split())
        index[(label.language, normalized)].add(concept)
    require(not any(len(concepts) > 1 and new_concepts & concepts for concepts in index.values()),
            "New preferred label duplicates another concept")

    provenance = new.graph(G.provenance)
    for subject, predicate, value, context in added:
        if context == G.asserted:
            require(any((record, RDF.predicate, predicate) in provenance
                        and (record, RDF.object, value) in provenance
                        and (record, DCTERMS.source, None) in provenance
                        for record in provenance.subjects(RDF.subject, subject)),
                    f"Missing statement evidence: {subject} {predicate} {value}")
    records = {record for record in provenance.subjects(DCTERMS.type)
               if str(record).startswith(BASE + "review/preuniversity-")}
    require(len(records) == len(ledger["mappings"]), "Missing or duplicate review records")
    approved_urls = {source["url"] for source in ledger["sources"].values()}
    require(all(str(url).split("#page=")[0] in approved_urls
                for _, predicate, url, context in added
                if context == G.provenance and predicate in {PROV.hadPrimarySource, DCTERMS.source}),
            "Candidate contains a citation outside the approved ledger")
    old_rights = read(baseline / "manifest.json")["rights"]
    new_rights = read(candidate / "manifest.json")["rights"]
    for field in ("public_exclusions", "withheld_dependent_claims"):
        require(old_rights[field] == new_rights[field], f"RC6 rights policy changed: {field}")
    require(old_counts["alignments"] == new_counts["alignments"], "Source identity alignments changed")
    return {"removed_quads": 0, "added_quads": dict(sorted(Counter(
                str(context).rsplit("/", 1)[-1] for _, _, _, context in added).items())),
            "new_concepts": len(new_concepts), "source_mappings": len(records),
            "preserved_redirect_edges": len(redirects), "new_preferred_label_duplicates": 0,
            "hierarchy_cycles": 0, "missing_new_assertion_provenance": 0,
            "unapproved_added_citations": 0, "preserved_rights_exclusions": len(old_rights["public_exclusions"])}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    write(args.report, verify_delta(args.baseline, args.candidate))

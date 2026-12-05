"""Verify graph preservation, the entire legacy ledger and Pass 3 evidence against Pass 2."""
import argparse
from collections import Counter
import json
from pathlib import Path

from rdflib import Dataset, Literal, RDF, SKOS, URIRef
from rdflib.namespace import DCTERMS, PROV

from pipeline.common import C, G, V, checksum, read, write
from pipeline.curate import finite_evidence
from pipeline.curate.legacy_pass3 import LEDGER, rows
from pipeline.curate.relations import statement_for
from pipeline.package_check import verify
from pipeline.reconcile_pass3 import BASELINE_SHA, SCIENTIFIC


def compare(baseline, candidate):
    old_meta, new_meta = (read(path / "manifest.json") for path in (baseline, candidate))
    verify(baseline, BASELINE_SHA)
    verify(candidate)
    old, new = Dataset(), Dataset()
    for graph, path in ((old, baseline), (new, candidate)):
        graph.parse(path / "formal-sciences.nq", format="nquads")
    before, after = set(old.quads()), set(new.quads())
    added = after - before
    if before - after:
        raise ValueError(f"{len(before - after)} baseline statements were removed or replaced")
    if set(old.graph(G.alignments)) != set(new.graph(G.alignments)):
        raise ValueError("School and canonical source alignments must be preserved")
    for field in ("rights",):
        if old_meta[field] != new_meta[field]:
            raise ValueError(f"Unexpected change in {field}")
    for field in ("preuniversity_foundations", "preuniversity_curriculum"):
        if old_meta["quality"][field] != new_meta["quality"][field]:
            raise ValueError(f"Unexpected change in {field}")
    graph, provenance = new.graph(G.asserted), new.graph(G.provenance)
    for s, p, o, name in added:
        if name == G.asserted and str(s).startswith(str(C)):
            witness = statement_for((s, p, o))
            if ((witness, RDF.type, RDF.Statement) not in provenance
                    or provenance.value(witness, DCTERMS.source) is None):
                raise ValueError(f"No provenance on new scientific RDF assertion: {(s, p, o)}")

    legacy = read(LEDGER / "identities.json")["legacy"]
    reconciliation = [json.loads(row) for row in (LEDGER / "reconciliation.jsonl").read_text().splitlines()]
    decisions = Counter(row["decision"] for row in reconciliation)
    if (len(reconciliation) != 1997 or len({row["legacyIri"] for row in reconciliation}) != 1997
            or any(not row["legacyIri"].startswith(SCIENTIFIC) or not row["reason"] for row in reconciliation)
            or decisions != read(LEDGER / "reconciliation-summary.json")["decisions"]):
        raise ValueError("Invalid or incomplete legacy reconciliation")
    for row in reconciliation:
        iri, decision = row["legacyIri"], row["decision"]
        if iri in legacy:
            if (legacy[iri] != {key: row[key] for key in ("target", "decision")}
                    or (C[row["target"]], DCTERMS.source, URIRef(iri)) not in provenance):
                raise ValueError(f"Broken legacy correspondence {iri}")
        elif decision not in {"ambiguous", "deferred"}:
            raise ValueError(f"Unpublished correspondence {iri}")

    # Controls for the historical scientific audits. Graph placement never substitutes
    # for a scientific relationship and the legacy rejected forms remain unpublished.
    for subj, pred, obj, name in added:
        if (pred in {SKOS.exactMatch, SKOS.closeMatch}
                or str(pred).casefold().endswith(("prerequisite", "owl#equivalentclass", "owl#sameas"))
                or ("opendsa" in str(obj).lower() and name != G.provenance)):
            raise ValueError(f"Unexpected equivalence, prerequisite or excluded data: {subj} {pred} {obj}")
    if (C["gate-not"], V.implementsBooleanOperation, C["logical-negation"]) not in graph:
        raise ValueError("NOT gate lacks the scoped relationship to logical negation")
    if (C["gate-not"], V.specializes, C["boolean-algebra"]) in graph:
        raise ValueError("Historical NOT gate classification defect returned")
    for _, record in finite_evidence.finite_articles():
        if any((URIRef(premise["assertionIri"]), DCTERMS.description, Literal(premise["text"], lang="en"))
               not in provenance for premise in record["derivation"]["premises"]):
            raise ValueError(f"Unresolvable finite-proof premise: {record['id']}")

    domains = {}
    for label, item in (("before", old.graph(G.asserted)), ("after", graph)):
        domains[label] = dict(sorted(Counter(
            str(scheme).split("/")[-1] for _, scheme in item.subject_objects(SKOS.inScheme)).items()))
    relations = Counter(
        str(p).split("/")[-1] for s, p, o, name in added
        if name == G.asserted and str(p).startswith(str(V)) and (s, RDF.type, SKOS.Concept) in graph
        and (o, RDF.type, SKOS.Concept) in graph)
    distinct_schemes = sum(
        name == G.asserted and str(p).startswith(str(V)) and (s, RDF.type, SKOS.Concept) in graph
        and (o, RDF.type, SKOS.Concept) in graph and graph.value(s, SKOS.inScheme) != graph.value(o, SKOS.inScheme)
        for s, p, o, name in added)
    if sum(relations.values()) != len(rows("relations")):
        raise ValueError("Unexpected count of new typed scientific relations")
    return {"baseline_manifest_sha256": BASELINE_SHA, "candidate_manifest_sha256": checksum(candidate / "manifest.json"),
            "before": old_meta["counts"], "after": new_meta["counts"], "removed_statements": 0,
            "domains": domains, "relation_types": dict(relations), "cross_scheme_typed_relations": distinct_schemes,
            "legacy": decisions, "scientific_delta": new_meta["quality"]["legacy_pass3"],
            "formal_characterisation": new_meta["quality"]["pass3_scientific_evidence"],
            "preserved_curriculum": new_meta["quality"]["preuniversity_curriculum"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    write(args.output, compare(args.baseline, args.candidate))


if __name__ == "__main__":
    main()

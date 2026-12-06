"""Reconcile bounded educational candidates and private discovery fingerprints."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path

from rdflib import Graph, RDF, SKOS

from pipeline.common import C, read, write
from pipeline.curate.scientific_pass4 import live
from pipeline.discover_pass5 import normalized
from pipeline.reconcile_pass5 import LEDGER


def norm_keys(label):
    label = str(label)
    candidates = {label, label.partition(" (")[0]}
    return {sha256(term.encode()).hexdigest()[:16] for value in candidates if (term := normalized(value))}


def run(private, discovery, baseline, candidate, output, public_receipt=None):
    decisions = {row["legacyIri"]: row for row in map(
        json.loads, (LEDGER / "reconciliation.jsonl").read_text().splitlines())}
    publication = read(LEDGER / "publication.json")
    old_nodes = set(Graph().parse(baseline / "formal-sciences.ttl").subjects(RDF.type, SKOS.Concept))
    old_iris = {str(node) for node in old_nodes}
    bounded, by_collection = [], defaultdict(Counter)
    for row in read(private)["candidates"]:
        if row["disposition"] != "pending":
            continue
        records = [decisions[iri] for iri in row["candidateReferences"] if iri in decisions]
        targets = {record["target"] for record in records if record.get("target")}
        if len(targets) == 1:
            target, = targets
            status = "admitted-pass5" if C[target] not in old_nodes else "reconciled-to-existing"
            new_record = {"target": str(C[target]), "disposition": status}
        else:
            status = ("multiple-canonical-targets" if targets else
                      "scientific-or-identity-blocker" if any(r["decision"] == "deferred" for r in records)
                      else "retained-private")
            new_record = {"disposition": status, "candidateTargets": sorted(str(C[t]) for t in targets),
                          "reasonCodes": sorted({r["reasonCode"] for r in records if "reasonCode" in r})}
        bounded.append({**row, **new_record})
        for collection in row["collections"]:
            by_collection[collection][status] += 1
    if len(bounded) != 733:
        raise ValueError(f"Expected all 733 bounded pending candidates, found {len(bounded)}")

    graph = Graph().parse(candidate / "formal-sciences.ttl")
    labels = defaultdict(set)
    hints = [("math-decimal-fraction", ("dividing decimals",)), ("math-fraction-equivalent", ("equal and equivalent",)),
             ("math-inequality", ("inequality",)), ("math-square-root", ("square root",)),
             ("math-scientific-notation", ("scientific notation",)), ("math-surface-area", ("surface area",)),
             ("math-circle-area", ("area of a circle",)), ("stat-dot-plot", ("dot plot", "dot plots and histograms")),
             ("math-rigid-transformation", ("rigid transformations",)),
             ("math-linear-system", ("systems of linear equations",)),
             ("algo-kd-tree", ("kd tree",)), ("program-early-loop-exit", ("early loop exit",))]
    for predicate in (SKOS.prefLabel, SKOS.altLabel):
        for node, label in graph.subject_objects(predicate):
            if live(graph, node):
                for key in norm_keys(label):
                    labels[key].add(str(node))
    contextual = defaultdict(set)
    for slug, signals in hints:
        expected = publication["concepts"][slug]["target"]
        for signal in signals:
            for key in norm_keys(signal):
                contextual[key].add(str(C[expected]))
    scans = {name: read(discovery / (name + "-discovery.json")) for name in ("w001", "tower", "paradis")}
    members = defaultdict(list)
    for name, result in scans.items():
        for key in result["keys"]:
            members[key].append(name)
    discovered = []
    new_targets = set()
    for key, collections in sorted(members.items()):
        direct = labels[key]
        targets = direct or contextual[key]
        if len(targets) == 1:
            target, = targets
            status = ("related-context" if not direct else
                      "new-canonical" if target not in old_iris else "existing-canonical")
            if status == "new-canonical":
                new_targets.add(target)
        else:
            status = "ambiguous-match" if targets else "unresolved-phrase"
        discovered.append({"frequencyKey": key, "collections": collections, "disposition": status,
                           "targets": sorted(targets), "match": "label-exact" if direct else
                           "editorial-context" if contextual[key] else "none"})
    summary = {"bounded_examined": len(bounded), "bounded_by_disposition": Counter(r["disposition"] for r in bounded),
               "bounded_by_collection": by_collection,
               "unbounded_normalized_union": len(discovered),
               "unbounded_by_disposition": Counter(r["disposition"] for r in discovered),
               "discovered_new_canonical_targets": len(new_targets),
               "collections": {name: {k: v for k, v in scan.items() if k != "keys"} for name, scan in scans.items()},
               "scope": "Deduplication by normalized phrase SHA-256 prefix. Matches are vocabulary signals, independently verified definitions determine admission. Unresolved phrases include administrative text and unreviewed subject material."}
    write(output / "private-educational-inventory.json", {"bounded": bounded, "discovered": discovered})
    write(output / "educational-coverage.json", summary)
    if public_receipt:
        write(public_receipt, summary)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("private", "discovery", "baseline", "candidate", "output"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--public-receipt", type=Path)
    args = parser.parse_args()
    run(args.private, args.discovery, args.baseline, args.candidate, args.output, args.public_receipt)


if __name__ == "__main__":
    main()

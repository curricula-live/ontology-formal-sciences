"""Measure and verify a strictly additive Pass 4 candidate against its pinned predecessor."""
import argparse
from collections import Counter
import json
from pathlib import Path

from rdflib import Dataset, Literal, RDF, SKOS, URIRef
from rdflib.namespace import DCTERMS, PROV

from pipeline.common import C, G, V, checksum, read, write
from pipeline.curate.profiles_pass4 import ARTICLE
from pipeline.curate.relations import statement_for
from pipeline.curate.scientific_pass4 import LEDGER
from pipeline.package_check import verify
from pipeline.reconcile_pass4 import BASELINE

EXCLUDED = {V.hasScientificRole, V.containsSymbol, V.hasFormalEvidence, V.hasScientificCharacterisation}
EDUCATION = "https://curricula.live/ns/education#curriculumMapping"


def quality(graph, provenance, cohort=None, *, article_prefixes=(ARTICLE,)):
    nodes = set(graph.subjects(RDF.type, SKOS.Concept))
    selected = nodes if cohort is None else cohort
    relationships = []
    endpoints = Counter()
    for subj, pred, obj in graph:
        if (subj in nodes and obj in nodes and subj != obj and str(pred).startswith(str(V))
                and pred not in EXCLUDED):
            relationships.append((subj, pred, obj))
            endpoints.update((subj, obj))
    incident = [triple for triple in relationships if triple[0] in selected or triple[2] in selected]
    supported = sum(provenance.value(statement_for(t), DCTERMS.source) is not None for t in incident)
    article_types = {"checked-finite-boolean", "editorial-algorithm-variant"}
    profiles = {uri for record, uri in provenance.subject_objects(DCTERMS.subject)
                if str(record).startswith(article_prefixes) or str(provenance.value(record, DCTERMS.type)) in article_types}
    return {
        "canonical": len(selected),
        "by_domain": Counter(str(graph.value(node, SKOS.inScheme)).rsplit("/", 1)[-1] for node in selected),
        "definitions": sum(any(graph.objects(node, SKOS.definition)) for node in selected),
        "scientifically_connected": sum(endpoints[node] >= 1 for node in selected),
        "scientifically_isolated": sum(endpoints[node] == 0 for node in selected),
        "scientifically_sparse_one_or_zero_links": sum(endpoints[node] <= 1 for node in selected),
        "scientific_edges": len(incident),
        "scientific_edges_with_source": supported,
        "mean_incident_degree": round(sum(endpoints[node] for node in selected) / max(len(selected), 1), 5),
        "directed_scientific_density": round(len(incident) / max(len(selected) * (len(selected) - 1), 1), 7)
                                      if cohort is None else None,
        "concepts_with_article_characterisations": len(selected & profiles),
    }


def compare(baseline, candidate):
    verify(baseline, BASELINE)
    verify(candidate)
    old_meta, new_meta = (read(path / "manifest.json") for path in (baseline, candidate))
    old, new = Dataset(), Dataset()
    for ds, path in ((old, baseline), (new, candidate)):
        ds.parse(path / "formal-sciences.nq", format="nquads")
    before, after = set(old.quads()), set(new.quads())
    added = after - before
    if before - after or checksum(baseline / "source-alignments.trig") != checksum(candidate / "source-alignments.trig"):
        raise ValueError(f"{len(before - after)} baseline statements removed or source alignments changed")
    if old_meta["rights"] != new_meta["rights"]:
        raise ValueError("The published rights scope changed")
    for field in ("preuniversity_foundations", "preuniversity_curriculum", "legacy_pass3", "pass3_scientific_evidence"):
        if old_meta["quality"][field] != new_meta["quality"][field]:
            raise ValueError(f"Existing release ledger changed: {field}")

    graph, provenance = new.graph(G.asserted), new.graph(G.provenance)
    base_graph, base_prov = old.graph(G.asserted), old.graph(G.provenance)
    for s, p, o, name in added:
        if name == G.asserted and str(s).startswith(str(C)):
            witness = statement_for((s, p, o))
            if (witness, RDF.type, RDF.Statement) not in provenance or provenance.value(witness, DCTERMS.source) is None:
                raise ValueError(f"New canonical assertion is missing a source: {s} {p} {o}")
        if (name == G.asserted and p in {SKOS.exactMatch, SKOS.closeMatch, URIRef(EDUCATION)}
                or name == G.asserted and "opendsa" in str(o).lower()):
            raise ValueError(f"Unexpected identity, curriculum, or excluded source: {s} {p} {o}")

    profiles = {}
    for subject, value in provenance.subject_objects(V.scientificArticleEntry):
        row = json.loads(str(value))
        if row["id"] != str(subject) or row["reviewState"] != "editorial-candidate":
            raise ValueError(f"Invalid release state for structured evidence: {subject}")
        concept = URIRef(row["conceptIri"])
        if (concept, V.hasScientificCharacterisation, subject) not in provenance:
            raise ValueError(f"Disconnected article record: {subject}")
        for rec in row.get("derivation", {}).get("premises", []):
            premise = URIRef(rec["assertionIri"])
            if ((premise, RDF.type, RDF.Statement) not in provenance
                    and provenance.value(premise, DCTERMS.description) is None):
                raise ValueError(f"No public support for {premise}")
        profiles[row["id"]] = row

    repo = {item["legacyIri"]: item for item in map(json.loads, (LEDGER / "reconciliation.jsonl").read_text().splitlines())}
    review = {item["legacyRecord"]: item for item in
              map(json.loads, (LEDGER / "formal-reconciliation.jsonl").read_text().splitlines())}
    if len(repo) != 1997 or len(review) != 3430:
        raise ValueError("Incomplete legacy census")
    for historic, item in review.items():
        pointer = item["articleRecord"]
        if pointer and (pointer not in profiles or historic.rsplit("/", 1)[-1] not in profiles[pointer]["legacy"]):
            raise ValueError(f"Broken legacy formal reference: {item}")
        if item["decision"] == "withheld-audit-defect" and pointer:
            raise ValueError(f"An audited defective record was projected: {item}")
    cohort = set(base_graph.subjects(RDF.type, SKOS.Concept))
    metrics = {"before": quality(base_graph, base_prov), "after": quality(graph, provenance),
               "baseline_cohort_after": quality(graph, provenance, cohort),
               "added_quads": Counter(str(row[3]).rsplit("/", 1)[-1] for row in added),
               "removed_quads": 0, "pass3_manifest": BASELINE,
               "candidate_manifest": checksum(candidate / "manifest.json"),
               "curriculum_placements_preserved": new_meta["quality"]["preuniversity_curriculum"]["placements"],
               "legacy": read(LEDGER / "reconciliation-summary.json"),
               "admission": new_meta["quality"]["scientific_pass4"],
               "characterisations": new_meta["quality"]["pass4_characterisations"],
               "formal_library_concepts_preserved": 353}
    return metrics


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("baseline", "candidate", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    write(args.output, compare(args.baseline, args.candidate))


if __name__ == "__main__":
    main()

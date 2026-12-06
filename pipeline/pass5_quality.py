"""Verify an additive Pass 5 release and produce its per-concept quality inventory."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

from rdflib import Dataset, Literal, OWL, RDF, SKOS, URIRef
from rdflib.namespace import DCTERMS, PROV

from pipeline.common import C, G, V, checksum, read, write
from pipeline.curate.profiles_pass4 import ARTICLE as PASS4_ARTICLE
from pipeline.curate.profiles_pass5 import ARTICLE as PASS5_ARTICLE
from pipeline.curate.relations import statement_for
from pipeline.package_check import verify
from pipeline.pass4_delta import EXCLUDED, quality
from pipeline.reconcile_pass5 import BASELINE, LEDGER

EXCLUDED_SOURCE_MARKERS = ("opendsa", "teach computing")
PLACEMENT = URIRef("https://curricula.live/ns/education#curriculumMapping")


def load_dataset(path):
    dataset = Dataset()
    dataset.parse(path / "formal-sciences.nq", format="nquads")
    return dataset


def extra(graph, provenance):
    nodes = set(graph.subjects(RDF.type, SKOS.Concept))
    multilingual = defaultdict(set)
    aliases = Counter()
    for concept, term in graph.subject_objects(SKOS.prefLabel):
        if concept in nodes and term.language:
            multilingual[concept].add(term.language)
    for concept, term in graph.subject_objects(SKOS.altLabel):
        if concept in nodes:
            aliases[term.language or "untagged"] += 1
    entries = []
    for _, value in provenance.subject_objects(V.scientificArticleEntry):
        entries.append(json.loads(str(value)))
    return {"concepts_with_preferred_labels_in_multiple_languages": sum(len(langs) > 1 for langs in multilingual.values()),
            "preferred_labels_by_language": Counter(lang for langs in multilingual.values() for lang in langs),
            "aliases_by_language": aliases, "structured_records": Counter(row["kind"] for row in entries),
            "structured_rules": sorted({row["derivation"]["ruleIri"] for row in entries if "derivation" in row}),
            "concepts_with_definition_provenance": sum(
                any(provenance.value(statement_for((concept, SKOS.definition, body)), DCTERMS.source) is not None
                    for body in graph.objects(concept, SKOS.definition)) for concept in nodes)}


def concept_inventory(graph, alignment, provenance, legacy):
    nodes = set(graph.subjects(RDF.type, SKOS.Concept))
    linked = defaultdict(Counter)
    evidence = defaultdict(Counter)
    entries = defaultdict(list)
    by_concept = defaultdict(list)
    for row in legacy:
        if row.get("target"):
            by_concept[C[row["target"]]].append(row)
    for s, p, o in graph:
        if (s in nodes and o in nodes and s != o and str(p).startswith(str(V)) and p not in EXCLUDED):
            linked[s]["outgoing"] += 1
            linked[o]["incoming"] += 1
            if provenance.value(statement_for((s, p, o)), DCTERMS.source) is not None:
                evidence[s]["outgoing"] += 1
                evidence[o]["incoming"] += 1
    for s, value in provenance.subject_objects(V.scientificArticleEntry):
        art = json.loads(str(value))
        entries[URIRef(art["conceptIri"])].append({"record": str(s), "kind": art["kind"],
                                                  "state": art["reviewState"],
                                                  "checked": art.get("derivation", {}).get("status") == "checked"})
    for node in sorted(nodes):
        defs = sorted(graph.objects(node, SKOS.definition))
        labels = sorted((v.language or "", str(v)) for v in graph.objects(node, SKOS.prefLabel))
        aliases = sorted((v.language or "", str(v)) for v in graph.objects(node, SKOS.altLabel))
        yield {"conceptIri": str(node), "scheme": str(graph.value(node, SKOS.inScheme)),
               "preferredLabels": labels, "aliases": aliases,
               "active": (node, OWL.deprecated, Literal(True)) not in graph,
               "redirectTo": sorted(map(str, graph.objects(node, DCTERMS.isReplacedBy))),
               "historicalIdentities": sorted(row["legacyIri"] for row in by_concept[node]),
               "definitions": len(defs),
               "definitionsWithSources": sum(provenance.value(statement_for((node, SKOS.definition, text)), DCTERMS.source)
                                             is not None for text in defs),
               "declaredSourceAlignments": sum(1 for _ in alignment.triples((node, None, None))),
               "scientificRelations": linked[node], "scientificRelationsWithSources": evidence[node],
               "scopedArticleRecords": sorted(entries[node], key=lambda item: item["record"])}


def compare(baseline, candidate, output):
    verify(baseline, BASELINE)
    verify(candidate)
    old_meta, new_meta = (read(path / "manifest.json") for path in (baseline, candidate))
    old, new = load_dataset(baseline), load_dataset(candidate)
    before, after = set(old.quads()), set(new.quads())
    added = after - before
    if before - after or checksum(baseline / "source-alignments.trig") != checksum(candidate / "source-alignments.trig"):
        raise ValueError(f"{len(before - after)} baseline statements removed or source alignments changed")
    if old_meta["rights"] != new_meta["rights"]:
        raise ValueError("The published rights scope changed")
    for field in ("preuniversity_foundations", "preuniversity_curriculum", "legacy_pass3", "pass3_scientific_evidence",
                  "scientific_pass4", "pass4_characterisations"):
        if old_meta["quality"][field] != new_meta["quality"][field]:
            raise ValueError(f"Existing release ledger changed: {field}")
    graph, provenance = new.graph(G.asserted), new.graph(G.provenance)
    base_graph, base_prov = old.graph(G.asserted), old.graph(G.provenance)
    for s, p, o, name in added:
        if name == G.asserted and str(s).startswith(str(C)):
            witness = statement_for((s, p, o))
            if (witness, RDF.type, RDF.Statement) not in provenance or provenance.value(witness, DCTERMS.source) is None:
                raise ValueError(f"New canonical assertion is missing a source: {s} {p} {o}")
        if (name == G.asserted and p in {SKOS.exactMatch, SKOS.closeMatch, PLACEMENT}
                or name in {G.asserted, G.provenance} and any(marker in str(o).casefold() for marker in EXCLUDED_SOURCE_MARKERS)):
            raise ValueError(f"Unexpected identity, curriculum, or excluded source: {s} {p} {o}")
    legacy = list(map(json.loads, (LEDGER / "reconciliation.jsonl").read_text().splitlines()))
    formal = list(map(json.loads, (LEDGER / "formal-reconciliation.jsonl").read_text().splitlines()))
    if len(legacy) != 1997 or len(formal) != 3430 or len({row["legacyIri"] for row in legacy}) != len(legacy):
        raise ValueError("Incomplete legacy census")
    referenced = {ref for row in formal if row["articleRecord"] and (ref := row["articleRecord"]).startswith(PASS5_ARTICLE)}
    profiles = set()
    for entry, value in provenance.subject_objects(V.scientificArticleEntry):
        if not str(entry).startswith(PASS5_ARTICLE):
            continue
        row = json.loads(str(value))
        if row["id"] != str(entry) or row["reviewState"] != "editorial-candidate" or (
                URIRef(row["conceptIri"]), V.hasScientificCharacterisation, entry) not in provenance:
            raise ValueError(f"Invalid staged article {entry}")
        profiles.add(str(entry))
        for premise in row.get("derivation", {}).get("premises", []):
            source = URIRef(premise["assertionIri"])
            if ((source, RDF.type, RDF.Statement) not in provenance
                    and provenance.value(source, DCTERMS.description) is None):
                raise ValueError(f"Unresolved derivation premise {source}")
    if not referenced <= profiles:
        raise ValueError("Historical article link lost")
    cohort = set(base_graph.subjects(RDF.type, SKOS.Concept))
    old_metrics = quality(base_graph, base_prov) | extra(base_graph, base_prov)
    new_metrics = quality(graph, provenance, article_prefixes=(PASS4_ARTICLE, PASS5_ARTICLE)) | extra(graph, provenance)
    metrics = {"before": old_metrics, "after": new_metrics,
               "baseline_cohort_after": quality(graph, provenance, cohort, article_prefixes=(PASS4_ARTICLE, PASS5_ARTICLE)),
               "added_quads": Counter(str(row[3]).rsplit("/", 1)[-1] for row in added),
               "removed_quads": 0, "pass4_manifest": BASELINE,
               "candidate_manifest": checksum(candidate / "manifest.json"),
               "curriculum_placements_preserved": new_meta["quality"]["preuniversity_curriculum"]["placements"],
               "legacy": read(LEDGER / "reconciliation-summary.json"),
               "admission": new_meta["quality"]["scientific_pass5"],
               "characterisations": new_meta["quality"]["pass5_characterisations"]}
    write(output / "knowledge-quality.json", metrics)
    inventory = list(concept_inventory(graph, new.graph(G.alignments), provenance, legacy))
    with (output / "concept-quality-inventory.jsonl").open("w", encoding="utf-8") as stream:
        for record in inventory:
            stream.write(json.dumps(record, sort_keys=True, ensure_ascii=False) + "\n")
    write(output / "canonical-identity-crosswalk.json", {
        "canonicalManifestSha256": metrics["candidate_manifest"],
        "legacyMappings": [{"legacyIri": row["legacyIri"], "canonicalIri": str(C[row["target"]]),
                            "decision": row["decision"]} for row in legacy if row.get("target")],
        "canonicalRedirects": {row["conceptIri"]: row["redirectTo"] for row in inventory if row["redirectTo"]},
    })


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("baseline", "candidate", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    compare(args.baseline, args.candidate, args.output)


if __name__ == "__main__":
    main()

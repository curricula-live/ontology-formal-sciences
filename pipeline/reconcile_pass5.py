"""Reconcile Pass 5 candidates using the pinned legacy inventory and reviewed Pass 4 graph."""
import argparse
from collections import Counter, defaultdict
import csv
from pathlib import Path
import json
import re

from rdflib import Graph, RDF, SKOS

from pipeline.common import C, ROOT, V, checksum, read, write
from pipeline.curate.scientific_pass4 import batch_records, live
from pipeline.formal_consumer import checked
from pipeline.formal_requalify import RC6_PROJECTION
from pipeline.normalize import label_key
from pipeline.reconcile_pass4 import jsonlines
from pipeline.reconcile_pass3 import LEGACY_SHA, SCIENTIFIC

LEDGER = ROOT / "reviews/approved/pass5"
BASELINE = "12dfff5846491d7b3c1a6eca44446fc55d2461445ef38e3760b75b9b04f30fcb"
RESEARCH = {
    "ict": "Application or classroom operation; establish a product-independent meaning and keep workflow instructions outside the scientific graph.",
    "media": "Media-editing technique or artifact needs a representation-specific definition and a separation from its application controls.",
    "society": "Navigational or social/ethical vocabulary belongs in a separate digital-citizenship or policy layer until its scientific scope is established.",
    "security": "Historical threat or security technique needs a narrowly scoped defensive definition and an explicit threat or protection model.",
    "programming": "Determine whether the record denotes syntax, a language implementation, an operation, or an abstract program meaning.",
    "semantic-roles": "This term names a role, relation or modelling parameter; determine whether it warrants a concept or a contextual assertion.",
    "semantic-core": "Confirm the relevant primary specification and its version or variant.",
    "networks": "Identify the relevant protocol layer, version, or architectural model before admitting the term.",
    "tcp-structure": "Check the RFC 9293 segment scope and field-level interpretation separately from executable transport logic.",
    "hardware": "Identify the physical artifact, functional category or interface standard and its required distinctions.",
    "systems": "Confirm the execution model, implementation level and distinction from a named tool or command.",
    "databases": "Determine whether the record denotes a relational abstraction, SQL construct, product feature or administrative operation.",
    "engineer": "Distinguish a software engineering method or property from a teaching activity or project document.",
    "engineering": "Distinguish a software engineering method or property from a teaching activity or project document.",
    "algorithms": "Identify the computational problem and the precise method, variant or cost model before admitting this term.",
    "structures": "Disambiguate the structure, typed values and operations, particularly mathematical objects versus implementation interfaces.",
    "representation": "Fix the encoded value, unit, bit-width, numerical convention or format version for the proposed scientific identity.",
    "foundations": "Establish a scientific scope and distinguish the subject, construct, proposition, process or mathematical object.",
    "core": "Distinguish the role of this label in the historical classification from an independently definable scientific meaning.",
    "web": "Separate a web standard or mechanism from an application category, service or social practice.",
    "files": "Verify the file format, byte profile or scope of the operation against the primary specification.",
    "formal-extensions": "Define the domain, boundary cases and guards before reusing the historical predicate or formal model.",
    "ai": "Clarify the task, model and evaluation setting and separate scientific methods from product or policy categories.",
    "extended": "Check scientific meaning in context and whether the term denotes a scoped property, a mathematical object or an application artifact.",
    "coverage-repairs": "A historical gap-fill needs confirmation of its scientific identity and whether it is a product feature, activity or general operation.",
}


def rows(name):
    with (LEDGER / (name + ".tsv")).open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream, delimiter="\t"))


def reconcile(legacy, predecessor, projection, output):
    if (checksum(legacy) != LEGACY_SHA or checksum(predecessor / "manifest.json") != BASELINE
            or checksum(projection / "manifest.json") != RC6_PROJECTION):
        raise ValueError("Pinned Pass 5 reconciliation input changed")
    old_meta = read(predecessor / "manifest.json")
    graph = Graph().parse(checked(predecessor, {"path": "formal-sciences.ttl",
                                              "sha256": old_meta["artifacts"]["formal-sciences.ttl"]}))
    meta = read(projection / "manifest.json")
    protected = {record["concept"].removeprefix(str(C)) for record in
                 read(checked(projection, {"path": "reviewed.json", "sha256": meta["artifacts"]["reviewed.json"]}))["alignments"]}
    previous = {row["legacyIri"]: row for row in map(json.loads,
                (LEDGER.parent / "pass4/reconciliation.jsonl").read_text().splitlines())}
    private = read(legacy)
    historical = {item["id"]: item for item in private["entities"]
                  if item["id"].startswith(SCIENTIFIC) and item["kind"] != "value"}
    by_name = defaultdict(list)
    for iri, item in historical.items():
        by_name[item["labels"]["en"]].append(iri)
    indexed = defaultdict(set)
    for pred in (SKOS.prefLabel, SKOS.altLabel):
        for node, label in graph.subject_objects(pred):
            if str(node).startswith(str(C)) and live(graph, node):
                indexed[label.language, label_key(str(label))].add(str(node).removeprefix(str(C)))
    entries = batch_records(LEDGER)
    overlaps = {row["id"]: row["target"] for row in rows("overlaps")}
    if set(overlaps) - entries.keys() or set(historical) != set(previous):
        raise ValueError("Unexpected overlap decisions or prior census")
    adopted, decisions = {}, {}

    def add(name, target, disposition, reason):
        ids = by_name[name]
        if len(ids) != 1 or ids[0] in adopted or previous[ids[0]].get("target"):
            raise ValueError(f"Stale or conflicting Pass 5 adoption: {name}")
        adopted[ids[0]] = (target, disposition, reason)

    for slug, row in entries.items():
        target = overlaps.get(slug, slug)
        new = slug not in overlaps
        parent = row["anchor"]
        if (new == live(graph, C[target]) or not live(graph, C[parent])
                or (new and (parent in protected or indexed["en", label_key(row["en"])]))):
            raise ValueError(f"Resolve the stale or colliding canonical decision for {slug}/{target}/{parent}")
        definition = new or (target not in protected and graph.value(C[target], SKOS.definition) is None)
        romanian = (not new and target not in protected and
                    not any(label.language == "ro" for label in graph.objects(C[target], SKOS.prefLabel)) and
                    target not in indexed["ro", label_key(row["ro"])])
        decisions[slug] = {"target": target, "new": new, "anchor": parent, "definition": definition,
                           "romanian_alias": romanian}
        if row["legacy"] != "-":
            disposition = "migrated" if new else "enriched" if definition or romanian else "represented"
            add(row["legacy"], target, disposition, "Scoped original definition and subject batch reviewed against the historical concept and canonical labels.")

    for row in rows("resolutions"):
        if not live(graph, C[row["target"]]) or row["decision"] not in {"represented", "merged-historical"}:
            raise ValueError(f"Unknown resolved target {row['target']}")
        add(row["legacy"], row["target"], row["decision"], row["rationale"])

    publications, held = {}, []
    new_ids = {row["target"] for row in decisions.values() if row["new"]}
    for row in rows("connections") + [
        {"subject": slug, "predicate": predicate, "object": other, "source": entry["source"]}
        for slug, entry in entries.items() for predicate, other in entry["relations"]
    ]:
        left, right = (decisions.get(row[key], {}).get("target", row[key]) for key in ("subject", "object"))
        triple = left, row["predicate"], right
        if not all(end in new_ids or live(graph, C[end]) for end in (left, right)):
            raise ValueError(f"Unresolved relationship endpoint {row}")
        if left == right or (C[left], V[row["predicate"]], C[right]) in graph or triple in publications:
            continue
        if protected.intersection((left, right)):
            held.append(dict(row, reason="formal-projection-context-protection"))
            continue
        publications[triple] = dict(row, subject=left, object=right)

    output.mkdir(parents=True, exist_ok=True)
    write(output / "publication.json", {"concepts": decisions, "relations": [publications[k] for k in sorted(publications)],
          "crosswalks": sorted((target, iri) for iri, (target, _, _) in adopted.items()), "historical_connections": {}})
    write(output / "protected-relationship-review.json", held)

    controls = {r["legacy"]: r for r in rows("blockers")}
    previous_targets = {row["legacyIri"]: row["target"] for row in previous.values() if row.get("target")}
    contexts = defaultdict(set)
    for item in private["assertions"]:
        if item.get("predicate") in {"broader", "broaderTopic", "hasOperation", "implements", "hasProperty"}:
            target = item["object"].get("id")
            if target in historical:
                contexts[item["subject"]].add(target)
    exact_sources = defaultdict(set)
    for item in private["assertions"]:
        if item.get("predicate") in {"classifiedUnder", "aboutConcept"}:
            associated = item["object"].get("id")
            if item["subject"] in historical and associated:
                exact_sources[item["subject"]].add(associated)
    by_module = defaultdict(Counter)
    statuses, transition = Counter(), Counter()
    final = {}
    for iri, row in sorted(previous.items()):
        updated = dict(row, pass4Decision=row["decision"])
        if iri in adopted:
            updated["target"], updated["decision"], updated["reason"] = adopted[iri]
            for field in ("reasonCode", "candidates"):
                updated.pop(field, None)
            transition[row.get("reasonCode", "previously-resolved")] += 1
        elif not row.get("target"):
            item = historical[iri]
            name = item["labels"]["en"]
            legacy_scopes = contexts[iri]
            terms = [("en", name), ("ro", item["labels"].get("ro", ""))]
            terms.extend(("en", label) for label in item.get("aliases", []) if isinstance(label, str))
            aliases = {slug for lang, term in terms for slug in indexed[lang, label_key(term)]}
            neighbourhood = sorted({previous_targets[old] for old in legacy_scopes if old in previous_targets})
            scored = []
            for slug in sorted(aliases):
                scope = graph.value(C[slug], SKOS.broader)
                has_context = scope is not None and str(scope).removeprefix(str(C)) in neighbourhood
                has_definition = graph.value(C[slug], SKOS.definition) is not None
                scored.append({"candidate": slug, "legacyContextMatchesParent": has_context,
                               "canonicalHasDefinition": has_definition})
            if name in controls:
                code, detail = controls[name]["code"], controls[name]["reason"]
                state = "deferred"
            elif row.get("reasonCode") in {"modelling-defect", "insufficient-evidence"}:
                code, detail = row["reasonCode"], row["reason"]
                state = "deferred"
            elif scored or row.get("reasonCode") in {"identity-ambiguous", "potential-duplication"}:
                code = "identity-scope-conflict" if len(scored) <= 1 else "potential-duplication"
                detail = "Candidate lexical aliases, available canonical definitions and previously mapped legacy context were checked as signals; a scope-equivalent match remains unverified."
                state = "deferred"
            else:
                code = "research-" + row["module"]
                detail = RESEARCH[row["module"]]
                state = "retained-private"
            updated.update(decision=state, reasonCode=code, reason=detail,
                           identitySignals={"candidates": scored, "resolvedContext": neighbourhood,
                                            "historicalTopicAssociationCount": len(exact_sources[iri])})
            updated.pop("candidates", None)
            statuses[code] += 1
        by_module[updated["module"]][updated["decision"]] += 1
        final[iri] = updated

    previous_formal = {row["legacyRecord"]: row for row in map(
        json.loads, (LEDGER.parent / "pass4/formal-reconciliation.jsonl").read_text().splitlines())}
    recovery = {}
    prefix = "https://curricula.live/knowledge/computing/record/"
    article = "https://curricula.live/id/formal-sciences/article/pass5/"
    for row in read(LEDGER / "characterisations.json"):
        for record_id in row.get("legacy", []):
            iri = prefix + record_id
            previous_record = previous_formal.get(iri)
            if (previous_record is None or iri in recovery or previous_record["articleRecord"]
                    or previous_record["decision"] == "withheld-audit-defect"
                    or final.get(previous_record["legacyConcept"], {}).get("target") != row["concept"]):
                raise ValueError(f"Stale, incompatible or audited historical formal source {iri} for {row['concept']}")
            recovery[iri] = article + row["concept"] + "/" + row["key"]
    formal_states = defaultdict(Counter)
    for iri, row in previous_formal.items():
        if target := final.get(row["legacyConcept"], {}).get("target"):
            row["target"] = target
            if row["decision"] == "pending-identity":
                row["decision"] = "pending-scientific-validation"
                row["reason"] = "Identity resolved; the historical expression, variant, model and safety guards need verification."
        if iri in recovery:
            row.update(decision="reexpressed-pass5", articleRecord=recovery[iri],
                       reason="Scoped original statement linked to the source record with compatible meaning; inherited formal claims require separate verification.")
        formal_states[row["category"]][row["decision"]] += 1
    jsonlines(output / "formal-reconciliation.jsonl", previous_formal.values())

    jsonlines(output / "reconciliation.jsonl", final.values())
    write(output / "reconciliation-summary.json", {
        "legacy_input_sha256": LEGACY_SHA, "baseline_manifest_sha256": BASELINE,
        "decisions": Counter(row["decision"] for row in final.values()),
        "resolved_from_previous_reason": transition, "remaining_by_reason": statuses,
        "by_module": by_module, "formal_records": formal_states,
        "formal_records_reexpressed": len(recovery), "protected_relations_held": len(held), "legacy_records_processed": len(final),
    })


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("legacy", "predecessor", "projection"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--out", type=Path, default=LEDGER)
    args = parser.parse_args()
    reconcile(args.legacy, args.predecessor, args.projection, args.out)


if __name__ == "__main__":
    main()

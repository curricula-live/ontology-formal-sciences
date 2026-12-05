"""Reconcile Pass 4 identities, formal records and historical relations from private legacy bytes."""
import argparse
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path

from rdflib import Graph, SKOS, RDF, OWL, Literal

from pipeline.common import C, V, checksum, read, write
from pipeline.curate.scientific_pass4 import LEDGER, batch_records, live
from pipeline.formal_consumer import checked
from pipeline.formal_requalify import RC6_PROJECTION
from pipeline.normalize import label_key
from pipeline.reconcile_pass3 import FORMAL_KINDS, LEGACY_SHA, SCIENTIFIC

BASELINE = "64b4b5b213fe506f2091dea80348adcf507b4d68eb74ba3fe37238bec8bb4b63"
FORMAL_STATES = {"reexpressed", "recovered-from-versioned-source"}
RECORD = "https://curricula.live/knowledge/computing/record/"


def rows(name):
    with (LEDGER / (name + ".tsv")).open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream, delimiter="\t"))


def jsonlines(path, records):
    with path.open("w", encoding="utf-8") as stream:
        for record in records:
            stream.write(json.dumps(record, sort_keys=True, ensure_ascii=False, separators=(",", ":")) + "\n")


def initial(baseline, legacy, rc6):
    if (checksum(legacy) != LEGACY_SHA or checksum(baseline / "manifest.json") != BASELINE
            or checksum(rc6 / "manifest.json") != RC6_PROJECTION):
        raise ValueError("Unexpected Pass 4 input digests")
    manifest = read(baseline / "manifest.json")
    graph = Graph().parse(checked(baseline, {"path": "formal-sciences.ttl",
                                           "sha256": manifest["artifacts"]["formal-sciences.ttl"]}))
    meta = read(rc6 / "manifest.json")
    projection = read(checked(rc6, {"path": "reviewed.json", "sha256": meta["artifacts"]["reviewed.json"]}))
    protected = {record["concept"].removeprefix(str(C)) for record in projection["alignments"]}
    return graph, read(legacy), protected


def reconcile(legacy, baseline, rc6, output):
    graph, historical, protected = initial(baseline, legacy, rc6)
    old = {row["id"]: row for row in historical["entities"]
           if row["id"].startswith(SCIENTIFIC) and row["kind"] != "value"}
    by_name = defaultdict(list)
    for iri, row in old.items():
        by_name[row["labels"]["en"]].append(iri)
    indexed = defaultdict(set)
    for pred in (SKOS.prefLabel, SKOS.altLabel):
        for node, label in graph.subject_objects(pred):
            if str(node).startswith(str(C)) and live(graph, node):
                indexed[label.language, label_key(str(label))].add(str(node).removeprefix(str(C)))
    concepts = batch_records()
    review = {row["id"]: row["target"] for row in rows("overlaps")}
    prior = {row["legacyIri"]: row for row in
             map(json.loads, (LEDGER.parent / "pass3/reconciliation.jsonl").read_text().splitlines())}
    if set(prior) != set(old) or set(review) - concepts.keys():
        raise ValueError("Incomplete legacy census or stale canonical overlap")
    identities, changes = {}, {}
    public = defaultdict(list)

    def bind(name, target, status):
        candidates = by_name[name]
        if len(candidates) != 1 or candidates[0] in changes:
            raise ValueError(f"Unresolved historical label {name}")
        iri, = candidates
        if prior[iri].get("target"):
            raise ValueError(f"Pass 4 must preserve an existing legacy crosswalk: {name}")
        changes[iri] = (target, status)
        public[target].append(iri)

    for slug, row in concepts.items():
        target = review.get(slug, slug)
        new = slug not in review
        if new == live(graph, C[target]):
            raise ValueError(f"Unresolved canonical identifier {target}")
        en_matches = indexed["en", label_key(row["en"])]
        if new and en_matches:
            raise ValueError(f"Explicitly review overlapping label {slug}: {sorted(en_matches)}")
        anchor = row["anchor"]
        if not live(graph, C[anchor]) or (new and anchor in protected):
            raise ValueError(f"Unavailable or protected editorial parent {anchor}")
        definition = new or (target not in protected and graph.value(C[target], SKOS.definition) is None)
        ro = (not new and target not in protected
              and not any(l.language == "ro" for l in graph.objects(C[target], SKOS.prefLabel))
              and target not in indexed["ro", label_key(row["ro"])])
        identities[slug] = {"target": target, "new": new, "anchor": anchor, "definition": definition, "romanian_alias": ro}
        if row["legacy"] != "-":
            bind(row["legacy"], target, "migrated" if new else "enriched" if definition or ro else "represented")
    for row in rows("resolutions"):
        if not live(graph, C[row["target"]]):
            raise ValueError(f"Unknown legacy resolution {row}")
        bind(row["legacy"], row["target"], "represented")

    connection_input = rows("connections") + [
        {"subject": slug, "predicate": predicate, "object": other, "source": row["source"]}
        for slug, row in concepts.items() for predicate, other in row["relations"]
    ]
    new_ids = {row["target"] for row in identities.values() if row["new"]}
    relations = {}
    held_relations = []
    for row in connection_input:
        left, right = (identities.get(row[key], {}).get("target", row[key]) for key in ("subject", "object"))
        triple = (left, row["predicate"], right)
        if not all(end in new_ids or live(graph, C[end]) for end in (left, right)):
            raise ValueError(f"Unresolved scientific relationship endpoint: {row}")
        if (C[left], V[row["predicate"]], C[right]) in graph or triple in relations:
            continue
        if protected.intersection((left, right)):
            held_relations.append(dict(row, reason="formal-projection-context-protection"))
            continue
        relations[triple] = dict(row, subject=left, object=right)

    reviewed_connections = {}
    catalog = {row["id"]: row for key in ("assertions", "semanticModels") for row in historical[key]}
    semantic_terms = {"implements": "implementsBooleanOperation", "hasOperation": "supportsOperation",
                      "hasProperty": "hasProperty", "produces": "canProduce"}
    for row in rows("historical-connection-review"):
        record = catalog[RECORD + row["record"]]
        details = record.get("details", {})
        subject = record.get("subject", record.get("entity"))
        predicate = record.get("predicate", details.get("property"))
        obj = record.get("object", {}).get("id", details.get("target"))
        triple = row["subject"], row["predicate"], row["object"]

        def canonical(iri):
            return changes[iri][0] if iri in changes else prior[iri].get("target")

        if (canonical(subject) != triple[0] or canonical(obj) != triple[2]
                or semantic_terms.get(predicate) != triple[1]
                or (triple not in relations and (C[triple[0]], V[triple[1]], C[triple[2]]) not in graph)):
            raise ValueError(f"Unjustified historical relationship crosswalk: {row}")
        reviewed_connections[record["id"]] = list(triple)

    output.mkdir(parents=True, exist_ok=True)
    write(output / "publication.json", {"concepts": identities,
                                        "crosswalks": sorted((target, iri) for target, iris in public.items() for iri in iris),
                                        "relations": [relations[k] for k in sorted(relations)],
                                        "historical_connections": reviewed_connections})
    if held_relations:
        write(output / "pending-protected-relations.json", held_relations)
    blockers = {row["legacy"]: row for row in rows("blockers")}
    verified, assigned = {}, {}
    reason_codes = ("unprocessed-capacity", "insufficient-evidence", "identity-ambiguous", "potential-duplication",
                    "modelling-defect", "rights-restrictions", "missing-implementation", "other-specific")
    backlog = Counter(dict.fromkeys(reason_codes, 0))
    deferred_cohort = Counter(dict.fromkeys(reason_codes, 0))
    summary = defaultdict(Counter)
    for iri, row in sorted(prior.items()):
        updated = dict(row, pass3Decision=row["decision"])
        if iri in changes:
            updated["target"], updated["decision"] = changes[iri]
            updated["reason"] = "Pass 4 identity and scope reviewed against the canonical graph; use the independently formulated scientific definition."
            updated.pop("candidates", None)
        if updated.get("target"):
            assigned[iri] = updated["target"]
        else:
            name = old[iri]["labels"]["en"]
            candidates = indexed["en", label_key(name)] | indexed["ro", label_key(old[iri]["labels"].get("ro", ""))]
            blocked = blockers.get(name)
            if blocked:
                reason, detail = blocked["reason"], blocked["detail"]
            elif len(candidates) > 1:
                reason, detail = "potential-duplication", "Several live canonical identities share a normalized English or Romanian term; scope comparison is pending."
            elif updated["decision"] == "ambiguous" or candidates:
                reason, detail = "identity-ambiguous", updated["reason"]
            else:
                reason, detail = "unprocessed-capacity", "No admission decision in Pass 4; review independently at the concept level before considering relationships or formal records."
            updated["reasonCode"] = reason
            updated["reason"] = detail
            if candidates:
                updated["candidates"] = sorted(candidates)
            backlog[reason] += 1
            if row["decision"] == "deferred":
                deferred_cohort[reason] += 1
        verified[iri] = updated
        summary[updated["module"]][updated["decision"]] += 1
    jsonlines(output / "reconciliation.jsonl", verified.values())

    formal = {RECORD + row["record"]: row for row in rows("formal-recovery")}
    if len(formal) != len(rows("formal-recovery")):
        raise ValueError("Duplicate historical formal recovery decisions")
    layout = {RECORD + iri: (slug, field, value)
              for slug, offset, width, ids in read(LEDGER / "tcp-header-layout.json")
              for iri, field, value in zip(ids, ("fieldOffsetBits", "fieldWidthBits"), (offset, width), strict=True)}
    formal_report, historical_relations = [], []
    formal_counts = defaultdict(Counter)
    for category in FORMAL_KINDS:
        for record in sorted(historical[category], key=lambda row: row["id"]):
            iri, entity = record["id"], record["entity"]
            target = assigned.get(entity)
            details = record.get("details", {})
            historical_state = (record.get("reviewStatus") or record.get("claimStatus") or record.get("status"))
            recovery = formal.pop(iri, None)
            label = old.get(entity, {}).get("labels", {}).get("en")
            if recovery:
                state = recovery["state"]
                if state not in FORMAL_STATES or target != recovery["target"]:
                    raise ValueError(f"Formal recovery target/status did not match {iri}: {target}")
                if state == "recovered-from-versioned-source":
                    slug, field, value = layout[iri]
                    if (details.get("mode") != "versioned_source_supported" or details.get("property") != field
                            or details.get("value") != value or slug != target):
                        raise ValueError(f"Versioned field does not match the pinned historical source: {iri}")
                reason = "The public record is independently expressed and linked to this historical identifier."
            elif (label == "A* search" and category == "algorithms"
                  or label == "TCP" and category == "algorithms"
                  or label == "Tree root" and category in {"formalDefinitions", "classDefinitions"}):
                state, reason = "withheld-audit-defect", "The historical independent audit identified a missing or defective guard in this record class."
            elif details.get("mode") == "editorial_topic_association":
                state, reason = "editorial-association-only", "The historical model explicitly disallows unqualified scientific interpretation."
            elif not target:
                state, reason = "pending-identity", "The historical concept still lacks a resolved canonical crosswalk."
            else:
                state, reason = "pending-scientific-validation", "Check parameters, model scope, rights and evidence before recovering the characterisation."
            ptr = recovery["article"] if recovery else None
            formal_report.append({"legacyRecord": iri, "legacyConcept": entity, "category": category,
                                  "historicalStatus": historical_state, "target": target,
                                  "decision": state, "reason": reason, "articleRecord": ptr})
            formal_counts[category][state] += 1
            if category == "semanticModels" and (details.get("property") or details.get("target")):
                historical_relations.append({"legacyRecord": iri, "legacyConcept": entity, "target": target,
                                             "predicate": details.get("property"), "legacyObject": details.get("target"),
                                             "canonicalObject": assigned.get(details.get("target")),
                                             "decision": "recovered-scoped-relation" if iri in reviewed_connections else state})
    if formal:
        raise ValueError(f"Unresolved legacy formal record references: {sorted(formal)}")
    jsonlines(output / "formal-reconciliation.jsonl", formal_report)
    for assertion in historical["assertions"]:
        if assertion["predicate"] in {"hasOperation", "implements", "hasProperty", "byteWidth", "bitWidth"}:
            subject, object_id = assertion["subject"], assertion["object"].get("id")
            historical_relations.append({"legacyRecord": assertion["id"], "legacyConcept": subject,
                                         "target": assigned.get(subject), "predicate": assertion["predicate"],
                                         "legacyObject": object_id, "canonicalObject": assigned.get(object_id),
                                         "decision": "recovered-scoped-relation" if assertion["id"] in reviewed_connections
                                         else "pending-scientific-validation"})
    jsonlines(output / "historical-relations.jsonl", sorted(historical_relations, key=lambda row: row["legacyRecord"]))
    write(output / "reconciliation-summary.json", {
        "legacy_input_sha256": LEGACY_SHA, "baseline_manifest_sha256": BASELINE,
        "decisions": Counter(row["decision"] for row in verified.values()),
        "pass3_deferred_resolved": sum(prior[iri]["decision"] == "deferred" for iri in changes),
        "pass3_ambiguous_resolved": sum(prior[iri]["decision"] == "ambiguous" for iri in changes),
        "backlog_by_reason": backlog, "pass3_deferred_remaining_by_reason": deferred_cohort,
        "by_module": summary, "formal_records": formal_counts,
        "historical_relation_records": len(historical_relations),
        "historical_connections_recovered": len(reviewed_connections), "protected_relations_held": len(held_relations),
    })


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("legacy", "baseline", "rc6"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--out", type=Path, default=LEDGER)
    args = parser.parse_args()
    reconcile(args.legacy, args.baseline, args.rc6, args.out)


if __name__ == "__main__":
    main()

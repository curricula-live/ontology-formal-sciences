"""Reproduce the full Pass 3 legacy reconciliation using the pinned research inputs."""
import argparse
from collections import Counter, defaultdict
from pathlib import Path
import json

from rdflib import Graph, Literal, OWL, RDF, SKOS

from pipeline.common import C, checksum, read, write
from pipeline.curate.legacy_pass3 import LEDGER, rows
from pipeline.normalize import label_key
from pipeline.formal_consumer import checked
from pipeline.formal_requalify import RC6_PROJECTION

LEGACY_SHA = "4e6ff79570b68de6a6d1d1d4136dcb413e26b999af05fa0ea19cb329ab50df58"
BASELINE_SHA = "3ffbb04038b5a596f6d2919a627b1347f020277c30c79b075b66ccd0bc6187dc"
SCIENTIFIC = "https://curricula.live/knowledge/computing/concept/"
FORMAL_KINDS = ("formalDefinitions", "classDefinitions", "algorithms", "semanticModels")
AUDIT = {
    "A* search": "Distinguish graph search, reopening and heuristic assumptions; the historical algorithm is defective.",
    "Transmission Control Protocol": "Review transport state and segment handling against RFC 9293; the historical pseudocode is defective.",
    "Binary numeral system": "The Pass 1 numeral is a representation instance; a numeral system specifies allowable digits and their interpretation.",
    "Numeral system": "The historical general class needs a separate identity review alongside the narrower positional system.",
    "Greatest common divisor value": "Historical value/operation boundary needs review against the canonical mathematical operation.",
    "Tree root": "Historical uniqueness condition was incomplete; disconnected and empty cases require a fresh guard.",
    "NOT gate": "Do not reinstate the historical Boolean-algebra classification; use the realization of logical negation when independently supported.",
}


def reconcile(legacy, baseline, projection, output):
    if checksum(legacy) != LEGACY_SHA or checksum(baseline / "manifest.json") != BASELINE_SHA:
        raise ValueError("Pass 3 legacy or Pass 2 source digest differs from the pinned input")
    manifest = read(baseline / "manifest.json")
    graph = Graph().parse(checked(baseline, {"path": "formal-sciences.ttl",
                                           "sha256": manifest["artifacts"]["formal-sciences.ttl"]}))
    if checksum(projection / "manifest.json") != RC6_PROJECTION:
        raise ValueError("Protected RC6 formal projection digest changed")
    protected_meta = read(projection / "manifest.json")
    protected_review = read(checked(projection, {"path": "reviewed.json",
                                                "sha256": protected_meta["artifacts"]["reviewed.json"]}))
    protected = {record["concept"].removeprefix(str(C)) for record in protected_review["alignments"]}
    live = {str(node).removeprefix(str(C)) for node in graph.subjects(RDF.type, SKOS.Concept)
            if str(node).startswith(str(C)) and (node, OWL.deprecated, Literal(True)) not in graph}
    labels = defaultdict(set)
    for predicate in (SKOS.prefLabel, SKOS.altLabel):
        for node, label in graph.subject_objects(predicate):
            slug = str(node).removeprefix(str(C))
            if slug in live and label.language in {"en", "ro"}:
                labels[label.language, label_key(str(label))].add(slug)

    source = read(legacy)
    historical = {item["id"]: item for item in source["entities"]
                  if item["id"].startswith(SCIENTIFIC) and item["kind"] != "value"}
    by_name = defaultdict(list)
    for entity in historical.values():
        by_name[entity["labels"]["en"]].append(entity["id"])
    if len(historical) != 1997:
        raise ValueError("Incomplete legacy scientific inventory")
    counts = {field: Counter(record["entity"] for record in source[field])
              for field in FORMAL_KINDS}
    terms = {}
    selected = {}
    overlaps = {row["id"]: row["target"] for row in rows("overlaps")}

    def assign(name, target, status):
        if len(by_name[name]) != 1 or by_name[name][0] in selected:
            raise ValueError(f"Unresolved or duplicate historical identity: {name}")
        selected[by_name[name][0]] = {"target": target, "decision": status}

    for row in rows("concepts"):
        slug = row["id"]
        target = overlaps.get(slug, slug)
        new = slug not in overlaps
        if slug in terms or (target in live) == new:
            raise ValueError(f"Stale overlap decision: {slug}")
        romanian = (not new and target not in protected and
                    not any(label.language == "ro" for label in graph.objects(C[target], SKOS.prefLabel)) and
                    target not in labels["ro", label_key(row["ro"])])
        definition = new or (target not in protected and graph.value(C[target], SKOS.definition) is None)
        terms[slug] = {"target": target, "new": new, "definition": definition, "romanian_alias": romanian}
        if row["legacy"]:
            status = "migrated" if new else "enriched" if romanian or definition else "represented"
            assign(row["legacy"], target, status)

    for row in rows("existing"):
        if row["target"] not in live:
            raise ValueError(f"Missing Pass 2 correspondence target: {row}")
        assign(row["legacy"], row["target"], "represented")

    output.mkdir(parents=True, exist_ok=True)
    write(output / "identities.json", {"targets": terms, "legacy": selected})
    statuses = {
        "migrated": "Recover the scientific identity with an independently authored definition; the historical document is identity provenance.",
        "enriched": "Reuse the scoped Pass 2 identity and provide missing original editorial documentation or Romanian terminology.",
        "represented": "Reuse the reviewed Pass 2 identity and preserve its established public scientific description.",
    }
    by_module = defaultdict(Counter)
    with (output / "reconciliation.jsonl").open("w", encoding="utf-8") as ledger:
        for iri, item in sorted(historical.items()):
            name, module = item["labels"]["en"], item["module"]
            en = labels.get(("en", label_key(name)), set())
            ro = labels.get(("ro", label_key(item["labels"].get("ro", ""))), set())
            candidates = sorted(en | ro)
            record = {"legacyIri": iri, "module": module, "kind": item["kind"]}
            if item.get("identityKey", "").startswith("retained:https://"):
                record["provisionalIri"] = item["identityKey"].removeprefix("retained:")
            if iri in selected:
                record.update(selected[iri])
                reason = statuses[record["decision"]]
            elif name in AUDIT or candidates:
                record.update(decision="ambiguous", candidates=candidates)
                reason = AUDIT.get(name, "Lexical overlap only. Check formal scope, entity kind and source context before asserting identity.")
            else:
                record["decision"] = "deferred"
                if item["kind"] in {"algorithm", "method"}:
                    reason = "Verify algorithm variant, preconditions and output or complexity claims before scientific admission."
                elif item["kind"] in {"operation", "function"}:
                    reason = "Identify operands, result and governing language, formal structure or product before admission."
                elif module == "ict":
                    reason = "Separate scientific concepts from product features, workflows and learning outcomes; check the underlying source rights."
                elif any(index[iri] for index in counts.values()):
                    reason = "Review guarded conditions, semantic roles and formal scope; the historical status alone supplies no publication approval."
                else:
                    reason = "Find a rights-cleared primary reference and disambiguate scientific scope before publication."
            record["reason"] = reason
            record["historicalScientificRecords"] = {field: n for field, index in counts.items() if (n := index[iri])}
            by_module[module][record["decision"]] += 1
            ledger.write(json.dumps(record, sort_keys=True, ensure_ascii=False, separators=(",", ":")) + "\n")

    total = sum(by_module.values(), Counter())
    write(output / "reconciliation-summary.json", {
        "legacySha256": LEGACY_SHA, "pass2ManifestSha256": BASELINE_SHA,
        "concepts": len(historical), "assertions": len(source["assertions"]),
        "excludedTypedValues": sum(item["kind"] == "value" and item["id"].startswith(SCIENTIFIC)
                                  for item in source["entities"]),
        "historicalRecords": {field: len(source[field]) for field in FORMAL_KINDS},
        "decisions": dict(total), "byHistoricalModule": by_module,
    })


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("legacy", type=Path)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("projection", type=Path, help="Verified RC6 formal projection directory")
    parser.add_argument("--output", type=Path, default=LEDGER)
    args = parser.parse_args()
    reconcile(args.legacy, args.baseline, args.projection, args.output)


if __name__ == "__main__":
    main()

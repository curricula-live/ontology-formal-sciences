"""Generate aggregate corpus admission metrics without exporting source text or hits."""
import argparse
from collections import Counter
import json
from pathlib import Path

from pipeline.common import checksum, read, write
from pipeline.curate.scientific_pass4 import LEDGER
from pipeline.reconcile_pass4 import SCIENTIFIC


def report(inputs, output, private_output=None):
    dictionary = inputs / "lexicon.json"
    lexicon = list(read(dictionary))
    legacy = {row["legacyIri"]: row for row in
              map(json.loads, (LEDGER / "reconciliation.jsonl").read_text().splitlines())}
    editorial = read(LEDGER / "publication.json")["concepts"]
    identities = {}
    documents = set()
    datasets = {}
    for collection in ("w001", "tower", "paradis"):
        scan = read(inputs / (collection + "-scan.json"))
        extra = set(read(inputs / (collection + "-extra.json")))
        matches = {SCIENTIFIC + (lexicon[index] if isinstance(index, int) else index)
                   for index in scan["candidates"]}
        per_collection = {}
        for iri in sorted(matches):
            row = legacy[iri]
            resolved = row.get("target")
            if resolved:
                status = "admitted-in-pass4" if row["pass3Decision"] in {"deferred", "ambiguous"} and (
                    row["decision"] == "migrated") else "already-canonical"
            else:
                status = "pending"
            per_collection[iri] = {"target": resolved, "status": status, "key": resolved or iri}
        for key in extra:
            row = editorial[key]
            per_collection["term:" + key] = {"target": row["target"], "key": row["target"],
                                            "status": "admitted-in-pass4" if row["new"] else "already-canonical"}
        documents.update(scan.get("documentKeys", scan.get("digests", [])))
        identities.update(per_collection)
        datasets[collection] = {"distinct_legacy_lexical_hits": len(matches),
                                "supplemental_editorial_term_hits": len(extra),
                                "scanned_distinct_documents": scan["documents"],
                                "documents_with_legacy_term_hits": scan["documents_with_matches"],
                                "parse_failures": scan["parse_failures"],
                                **counts(per_collection)}
    write(output, {"lexicon_sha256": checksum(dictionary), "legacy_dictionary_identities": len(lexicon),
                   "scope": "Lexical candidates from an English and Romanian legacy dictionary and an editorial supplemental term list. A lexical hit is a research lead.",
                   "collections": datasets, "union": {"distinct_document_digests_by_80_bit_prefix": len(documents),
                                                     **counts(identities)}})
    if private_output:
        write(private_output, identities)


def counts(records):
    # Consolidate variants that have already been independently resolved to the same canonical IRI.
    canonical = {}
    priority = {"pending": 0, "already-canonical": 1, "admitted-in-pass4": 2}
    for row in records.values():
        key, status = row["key"], row["status"]
        if priority[status] >= priority.get(canonical.get(key), -1):
            canonical[key] = status
    return {"distinct_candidates": len(canonical), "by_disposition": Counter(canonical.values())}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--private-output", type=Path)
    args = parser.parse_args()
    report(args.inputs, args.output, args.private_output)

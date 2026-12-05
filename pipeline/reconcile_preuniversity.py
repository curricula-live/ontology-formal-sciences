"""Reconcile W001 into a private, per-record evidence inventory."""
import argparse
from collections import Counter, defaultdict
from hashlib import file_digest, sha256
from io import BytesIO
import json
import os
from pathlib import Path, PurePosixPath
import re
from zipfile import ZipFile


BATCHES = {
    "batch-01": "formal-sciences-educational-corpus-batch-01.zip",
    "batch-02": "formal-sciences-educational-corpus-batch-02-open-content.zip",
    "batch-03": "W001-batch-03-bulk.zip",
    "batch-04": "W001-batch-04-private-cs-complete.zip",
    "batch-05": "W001-final-acquisition.zip",
}
REMOTE = {
    "tower": "Tower-Ontology-Legacy-Sources.zip",
    "previous": "Tower-Previous-Ontology-96430f3.zip",
    "paradis": "Paradis-STEM-Curricula-Originals.zip",
}
CURRICULUM_ID = re.compile(r"^(CURR-\d+)_")
# W001 metadata records for publisher document identifiers verified in Tower's
# PDFs. The 2026–2028 byte digest also identifies Paradis CURR-009.
CURRICULUM_DOCUMENTS = {
    "cam-0478-2026-28": "e89c9629185d75b7e182e74460f1b0fd62e30c71f2ae4d67c9563123ca0558d1",
    "cam-0478-2029-31": "72388743a9a437f4dbd2be21e17d3ae0c582fdfa8c114447825d28bfcb192d54",
}


def member_digest(archive, member):
    with archive.open(member) as stream:
        return file_digest(stream, "sha256").hexdigest()


def digest_file(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def verified_members(path, expected):
    digest = digest_file(path)
    if digest != expected:
        raise ValueError(f"Archive digest mismatch: {path.name}")
    with ZipFile(path) as archive:
        members = {member.filename: member_digest(archive, member)
                   for member in archive.infolist() if not member.is_dir()}
        if len(members) != sum(not member.is_dir() for member in archive.infolist()):
            raise ValueError(f"Repeated member path: {path.name}")
    return {"archive_sha256": digest, "members": members}


def verify_bundle(path):
    with ZipFile(path) as bundle:
        manifest = json.loads(bundle.read("manifest.json"))
        archives = {}
        for record in manifest["bundled"]:
            name = record["path"]
            data = bundle.read(name)
            if len(data) != record["bytes"] or sha256(data).hexdigest() != record["sha256"]:
                raise ValueError(f"Bundle member digest mismatch: {name}")
            archives[PurePosixPath(name).name] = data
    return manifest, archives


def reconcile(manifest, bundled, remote, supplemental):
    w001_members = {}
    for batch, filename in BATCHES.items():
        with ZipFile(BytesIO(bundled[filename])) as archive:
            w001_members[batch] = {
                member.filename: member_digest(archive, member)
                for member in archive.infolist() if "/originals/" in "/" + member.filename
                and not member.is_dir()
            }
            if batch == "batch-05":
                registry = archive.read("registry/combined-sources.jsonl")
    if registry != bundled["W001-final-source-inventory.jsonl"]:
        raise ValueError("Bundle inventory and W001 final registry differ")
    rows = [json.loads(line) for line in registry.splitlines()]
    if len(rows) != 1717 or len({row["source_id"] for row in rows}) != len(rows):
        raise ValueError("Unexpected W001 record count or duplicate source identifier")

    by_digest, by_curriculum = defaultdict(list), defaultdict(list)
    for name in ("tower", "paradis"):
        for member, digest in remote.get(name, {}).get("members", {}).items():
            candidate = {"archive": name, "member": member, "sha256": digest}
            by_digest[digest].append(candidate)
            path = PurePosixPath(member)
            identifier = CURRICULUM_ID.match(path.name)
            if name == "paradis" and identifier and path.suffix.lower() == ".pdf":
                by_curriculum["legacy-paradis-" + identifier[1]].append(candidate)

    known_digests = {row.get("sha256") for row in rows}
    for path in supplemental:
        digest = digest_file(path)
        if digest not in known_digests:
            raise ValueError(f"Supplemental original has no pinned registry digest: {path.name}")
        by_digest[digest].append({"archive": "supplemental-original", "member": path.name, "sha256": digest})

    baseline_name = "ontology-formal-sciences-rc6-f631e44.zip"
    with ZipFile(BytesIO(bundled[baseline_name])) as archive:
        manifest_name, = (name for name in archive.namelist() if name.endswith("/dist/manifest.json")
                          or name == "dist/manifest.json")
        baseline = json.loads(archive.read(manifest_name))["sources"]

    records, digest_records = [], defaultdict(set)
    for row in rows:
        source_id = row["source_id"]
        digest = row.get("sha256")
        batch, path = row.get("artifact_batch"), row.get("local_relative_file_path")
        held = row["permitted_processing_status"] == "hold_for_acquisition_terms_review"
        matches = []
        if batch:
            if not digest or w001_members[batch].get(path) != digest:
                raise ValueError(f"Original path or digest mismatch: {source_id}")
            matches.append({"archive": batch, "member": path, "sha256": digest, "match": "registry-path"})
        matches.extend({**match, "match": "sha256"} for match in by_digest.get(digest, ()))
        if not digest:
            matches.extend({**match, "match": "publisher-document-id"}
                           for match in by_digest.get(CURRICULUM_DOCUMENTS.get(source_id), ()))
            matches.extend({**match, "match": "paradis-curriculum-id"}
                           for match in by_curriculum.get(source_id, ()))
        if held:
            status = "hold"
        elif matches:
            status = "original-verified"
        elif row["acquisition_status"] == "historical_manifest_external":
            status = "external-unresolved"
        else:
            status = "inventory-only"
        for match in matches:
            digest_records[match["sha256"]].add(source_id)
        baseline_sources = [
            {"source_id": key, "match": method}
            for key, source in baseline.items()
            for method, matched in (
                ("source-id", source_id == key),
                ("sha256", bool(digest and digest == source.get("sha256"))),
                ("source-url", bool(source.get("url") and row["direct_document_url"] == source["url"])),
            ) if matched
        ]
        records.append({"source_id": source_id, "status": status, "matches": matches,
                        "rc6_sources": baseline_sources,
                        "framework": row["framework_name"], "subject": row["subject"],
                        "registry_acquisition_status": row["acquisition_status"],
                        "processing_status": row["permitted_processing_status"]})

    duplicates = {digest: sorted(ids) for digest, ids in sorted(digest_records.items()) if len(ids) > 1}
    for record in records:
        record["duplicate_record_ids"] = sorted({
            duplicate for match in record["matches"] for duplicate in duplicates.get(match["sha256"], ())
            if duplicate != record["source_id"]
        })
    return {
        "summary": {
            "source_records": len(records),
            "registry_sha256": sha256(registry).hexdigest(),
            "status": dict(Counter(record["status"] for record in records)),
            "registry_acquisition_status": dict(Counter(row["acquisition_status"] for row in rows)),
            "batch_unique_members": {batch: len(members) for batch, members in w001_members.items()},
            "duplicate_sha256_groups": len(duplicates),
            "distinct_w001_original_digests": len({digest for members in w001_members.values()
                                                   for digest in members.values()}),
            "distinct_resolved_original_digests_including_hold": len(digest_records),
            "records_matching_rc6_sources": sum(bool(r["rc6_sources"]) for r in records),
            "unresolved_historical_source_ids": [r["source_id"] for r in records
                                                  if r["status"] == "external-unresolved"],
            "records_with_digest_aliases": sum(bool(r["duplicate_record_ids"]) for r in records),
            "remote_available": sorted(remote),
            "remote_blocked": sorted(set(REMOTE) - remote.keys()),
            "remote_members": {name: len(receipt["members"]) for name, receipt in remote.items()},
            "remote_unique_bytes": {name: len(set(receipt["members"].values())) for name, receipt in remote.items()},
            "verified_bundled_entries": len(manifest["bundled"]),
            "status_by_framework": {framework: dict(counts) for framework, counts in
                sorted(framework_counts(records).items())},
        },
        "records": records,
    }


def framework_counts(records):
    counts = defaultdict(Counter)
    for record in records:
        counts[record["framework"]][record["status"]] += 1
    return counts


def save_private(path, report):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "x", encoding="utf-8",
              opener=lambda filename, flags: os.open(filename, flags, 0o600)) as stream:
        json.dump(report, stream, ensure_ascii=False, indent=2, sort_keys=True)
        stream.write("\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path)
    for name in REMOTE:
        inputs = parser.add_mutually_exclusive_group()
        inputs.add_argument(f"--{name}", type=Path)
        inputs.add_argument(f"--{name}-receipt", type=Path)
    parser.add_argument("--original", type=Path, action="append", default=[],
                        help="Resolve a supplementary private original by its pinned W001 digest")
    parser.add_argument("--fingerprint", type=Path, help="Hash members of a remote archive in place")
    parser.add_argument("--expected-sha256", help="Manifest digest for --fingerprint")
    parser.add_argument("--output", type=Path, required=True, help="Private JSON output path")
    args = parser.parse_args()
    if args.fingerprint:
        if not args.expected_sha256:
            parser.error("--fingerprint requires --expected-sha256")
        save_private(args.output, verified_members(args.fingerprint, args.expected_sha256))
        return
    if not args.bundle:
        parser.error("--bundle is required for reconciliation")
    manifest, bundled = verify_bundle(args.bundle)
    expected = {PurePosixPath(row["path"].replace("\\", "/")).name: row["sha256"]
                for row in manifest["remote_only"]}
    remote = {}
    for name, filename in REMOTE.items():
        path, receipt = getattr(args, name), getattr(args, f"{name}_receipt")
        if path:
            remote[name] = verified_members(path, expected[filename])
        if receipt:
            remote[name] = json.loads(receipt.read_text())
            if remote[name]["archive_sha256"] != expected[filename]:
                raise ValueError(f"Remote receipt references a different archive: {filename}")
    report = reconcile(manifest, bundled, remote, args.original)
    save_private(args.output, report)
    print(json.dumps(report["summary"], ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()

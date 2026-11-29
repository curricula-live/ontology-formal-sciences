"""Restore the full RC3 primary extraction inventory from durable checkpoints."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import tempfile

from pipeline.common import checksum, read, write
from pipeline.formal import SOURCES as SOURCE_REGISTRY
from pipeline.formal_incremental import combine
from pipeline.formal_offsite import DraftStore
from pipeline.formal_partitions import batches
from pipeline.formal_raw_checkpoint import RawSnapshots

SOURCES = ("lean-core", "lean-std", "batteries", "cslib", "mathlib4")


def restore_batches(store, dest, record):
    snapshots = RawSnapshots(store, dest, record["source"])
    for batch in record["batches"]:
        if batch["returncode"]:
            continue
        raw = batch["raw"]
        key = raw.removesuffix(".jsonl")
        if raw != key + ".jsonl" or not snapshots.restore(key):
            raise ValueError(f"Missing pinned native batch: {record['source']}/{raw}")
    path = dest / "extraction.json"
    write(path, record)
    list(batches(path, record))


def restore(store, plan, output):
    assets = store.assets().values()
    profiles = read(plan)["sources"]
    result = {}
    for source in SOURCES:
        expected = profiles[source]
        name = f"-{source}-extraction.json"
        manifests = sorted((item for item in assets if item["name"].endswith(name)),
                           key=lambda x: (x["created_at"], x["id"]), reverse=True)
        dest = output / source
        dest.mkdir(parents=True, exist_ok=True)
        for asset in manifests:
            digest = asset["name"].removesuffix(name)
            if not re.fullmatch(r"[a-f0-9]{64}", digest):
                continue
            with tempfile.TemporaryDirectory(dir=dest) as tmp:
                path = Path(tmp) / "extraction.json"
                store.retrieve(asset, digest, path)
                record = read(path)
            planned = [batch["modules"] for batch in expected["batches"] if batch["returncode"] == 0]
            captured = [batch["modules"] for batch in record["batches"] if batch["returncode"] == 0]
            if (record["source"] != source or record["revision"] != expected["revision"]
                    or record["toolchain"] != expected["toolchain"] or captured != planned
                    or len(record["eligible"]) != expected["eligible_modules"]
                    or sorted(record["selected"]) != sorted(record["eligible"])
                    or record["missing_compiled_artifact"]):
                continue
            restore_batches(store, dest, record)
            result[source] = {"manifest_asset": asset["name"], "modules": len(record["eligible"]),
                              "batches": len(captured)}
            break
        else:
            raise ValueError(f"No complete pinned extraction manifest stored for {source}")
    return result


def add_native_profiles(store, profiles, output):
    registry = read(SOURCE_REGISTRY)["sources"]
    result = []
    for profile in read(profiles).get("native_profiles", []):
        source, mode = profile["source"], profile["mode"]
        expected = registry[source]["revision"]
        with tempfile.TemporaryDirectory(dir=output.parent, prefix=".native-profile-") as tmp:
            stage = Path(tmp)
            report_path = stage / "extraction.json"
            store.get(profile["sha256"], profile["filename"], report_path)
            record = read(report_path)
            if (record["source"], record["revision"]) != (source, expected):
                raise ValueError(f"Unexpected pinned inventory for {source}")
            incoming = stage / "incoming" / source
            incoming.mkdir(parents=True)
            restore_batches(store, incoming, record)
            target = output / source
            if mode == "add" and not target.exists():
                incoming.rename(target)
            elif mode == "append" and target.is_dir():
                merged = stage / "merged"
                existing = read(target / "extraction.json")
                retain_existing_batches(existing, incoming, record)
                combine(output, incoming.parent, merged, allow_context_growth=True)
                target.rename(stage / "previous")
                (merged / source).rename(target)
            else:
                raise ValueError(f"Invalid native input mode {mode} for {source}")
            result.append({"source": source, "mode": mode, "sha256": profile["sha256"],
                           "modules": sum(len(b["modules"]) for b in record["batches"] if b["returncode"] == 0)})
    return result


def retain_existing_batches(existing, incoming, report):
    """Keep published module observations and add only newly captured modules."""
    published = {module for batch in existing["batches"] if batch["returncode"] == 0
                 for module in batch["modules"]}
    kept = []
    for original in report["batches"]:
        modules = sorted(set(original["modules"]) - published)
        if not modules:
            continue
        batch = dict(original, modules=modules)
        if not batch["returncode"] and len(modules) != len(original["modules"]):
            key = hashlib.sha256(json.dumps([original["sha256"], modules]).encode()).hexdigest()
            raw = incoming / original["raw"]
            filtered = incoming / (key + ".jsonl")
            selected = set(modules)
            with raw.open("rb") as source, filtered.open("wb") as dest:
                for line in source:
                    row = json.loads(line)
                    if row["record_type"] == "environment_owner" or row["module"] in selected:
                        dest.write(line)
            batch.update(raw=filtered.name, sha256=checksum(filtered), raw_bytes=filtered.stat().st_size,
                         source_batch_sha256=original["sha256"])
        kept.append(batch)
    write(incoming / "extraction.json", dict(report, batches=kept))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository")
    parser.add_argument("commit")
    parser.add_argument("plan", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--secondary", action="store_true")
    args = parser.parse_args()
    store = DraftStore(args.repository, args.commit)
    action = add_native_profiles if args.secondary else restore
    print(json.dumps(action(store, args.plan, args.output), indent=2))

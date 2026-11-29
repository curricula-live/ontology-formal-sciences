"""Restore the full RC3 primary extraction inventory from durable checkpoints."""
import argparse
import json
from pathlib import Path
import re
import tempfile

from pipeline.common import read, write
from pipeline.formal_offsite import DraftStore
from pipeline.formal_partitions import batches
from pipeline.formal_raw_checkpoint import RawSnapshots

SOURCES = ("lean-core", "lean-std", "batteries", "cslib", "mathlib4")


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
        snapshots = RawSnapshots(store, dest, source)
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
            for batch in record["batches"]:
                raw = batch["raw"]
                key = raw.removesuffix(".jsonl")
                if raw != key + ".jsonl" or not snapshots.restore(key):
                    raise ValueError(f"Missing pinned native batch: {source}/{raw}")
            path = dest / "extraction.json"
            write(path, record)
            list(batches(path, record))
            result[source] = {"manifest_asset": asset["name"], "modules": len(record["eligible"]),
                              "batches": len(captured)}
            break
        else:
            raise ValueError(f"No complete pinned extraction manifest stored for {source}")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository")
    parser.add_argument("commit")
    parser.add_argument("plan", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    print(json.dumps(restore(DraftStore(args.repository, args.commit), args.plan, args.output), indent=2))

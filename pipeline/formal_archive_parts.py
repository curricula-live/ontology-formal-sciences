"""Distribute an existing corpus as independently verified source archives."""
import argparse
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
import shutil
import tarfile
import tempfile

from pipeline.common import checksum, read
from pipeline.formal_artifacts import inventory
from pipeline.formal_library import atomic_write
from pipeline.formal_partitions import check, generation_path

CONTRACT = "curricula.formal-corpus-parts/v1"
ASSET_LIMIT = 2 * 1024 ** 3
PART_TARGET = 256 * 1024 ** 2
DIGEST = re.compile(r"[0-9a-f]{64}")


def file_groups(manifest):
    shared = {
        "metadata": {"manifest.json", *(row["path"] for row in manifest["rights"])},
        "catalog": {manifest["catalog"]["path"]},
        "navigation": {manifest["navigation"][key]["path"] for key in ("rdf", "candidates")},
    }
    assigned = set().union(*shared.values())
    groups = dict(shared)
    for path in inventory(manifest):
        if path not in assigned:
            groups.setdefault(path.split("/")[0], set()).add(path)
    return groups


def file_digests(manifest):
    entries = [manifest["catalog"], *manifest["rights"], *manifest["navigation"].values()]
    for source in manifest["sources"]:
        entries.append(source["module_inventory"])
        for shard in source["partitions"]:
            entries.extend(shard.values())
    return {row["path"]: row["sha256"] for row in entries if isinstance(row, dict) and "path" in row}


def part_members(root, paths, target):
    group = []
    size = tarfile.RECORDSIZE
    for path in sorted(paths):
        file = root / path
        overhead = 4096 + (file.stat().st_size + 511) // 512 * 512
        if overhead + tarfile.RECORDSIZE >= ASSET_LIMIT:
            raise ValueError(f"Individual corpus file exceeds the asset size limit: {path}")
        if group and size + overhead > target:
            yield group
            group, size = [], tarfile.RECORDSIZE
        group.append(path)
        size += overhead
    if group:
        yield group


def pack_parts(corpus, storage, *, target=PART_TARGET):
    if not tarfile.RECORDSIZE <= target < ASSET_LIMIT:
        raise ValueError("Invalid target archive size")
    root = generation_path(corpus)
    manifest_path = root / "manifest.json"
    digest = checksum(manifest_path)
    manifest = read(manifest_path)
    check(root, parse_rdf=False)
    storage.mkdir(parents=True, exist_ok=True)
    parts = []
    for group, paths in sorted(file_groups(manifest).items()):
        for number, members in enumerate(part_members(root, paths, target)):
            filename = f"{digest}-{group}-{number:03d}.tar"
            with tempfile.TemporaryDirectory(dir=storage) as temporary:
                staged = Path(temporary) / filename
                with tarfile.open(staged, "w", format=tarfile.PAX_FORMAT) as archive:
                    for name in members:
                        file = root / name
                        if file.resolve() != root.resolve() / name:
                            raise ValueError(f"Unexpected corpus entry: {name}")
                        info = tarfile.TarInfo(name)
                        info.size, info.mode = file.stat().st_size, 0o644
                        with file.open("rb") as stream:
                            archive.addfile(info, stream)
                length = staged.stat().st_size
                if length >= ASSET_LIMIT:
                    raise ValueError(f"Archive exceeds the asset size limit: {filename}")
                sha = checksum(staged)
                destination = storage / filename
                if destination.exists():
                    if checksum(destination) != sha:
                        raise ValueError(f"Conflicting archive part: {filename}")
                else:
                    staged.rename(destination)
            parts.append(dict(group=group, filename=filename, sha256=sha, bytes=length, files=members))
    index = {"contract": CONTRACT, "generation": digest, "parts": parts}
    atomic_write(storage / f"{digest}-parts.json", index)
    return index


def selected_parts(index, sources):
    groups = {entry["group"] for entry in index["parts"]}
    if not set(sources) <= groups:
        raise ValueError(f"Unknown source archive groups: {sorted(set(sources) - groups)}")
    selection = {"metadata", *sources}
    return [entry for entry in index["parts"] if not sources or entry["group"] in selection]


def validate_index(index):
    generation = index["generation"]
    if index["contract"] != CONTRACT or not DIGEST.fullmatch(generation):
        raise ValueError("Invalid corpus parts index")
    names, files = set(), set()
    for part in index["parts"]:
        filename = part["filename"]
        if (not re.fullmatch(r"[A-Za-z0-9_.-]+\.tar", filename) or not filename.startswith(generation + "-")
                or filename in names or not DIGEST.fullmatch(part["sha256"])):
            raise ValueError(f"Invalid corpus archive part: {filename}")
        names.add(filename)
        for path in part["files"]:
            if path in files:
                raise ValueError(f"Duplicate corpus archive member: {path}")
            files.add(path)


def restore_parts(index_path, storage, destination, *, sources=()):
    index = read(index_path)
    validate_index(index)
    generation = index["generation"]
    destination.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination, prefix=".part-restore-") as temporary:
        stage = Path(temporary)
        parts = selected_parts(index, sources)
        # Read and authenticate the manifest before allowing any archive member path.
        metadata, = [p for p in parts if "manifest.json" in p["files"]]
        with tarfile.open(verified_part(storage, metadata), "r:") as tar:
            item = tar.getmember("manifest.json")
            if not item.isfile() or item.size > 16 * 1024 * 1024:
                raise ValueError("Invalid partitioned archive manifest")
            with tar.extractfile(item) as stream:
                payload = stream.read()
        if sha256(payload).hexdigest() != generation:
            raise ValueError("Corrupt corpus manifest")
        manifest = json.loads(payload)
        expected_groups = file_groups(manifest)
        joined = defaultdict(set)
        for part in index["parts"]:
            joined[part["group"]].update(part["files"])
        if dict(joined) != expected_groups:
            raise ValueError("Part inventory differs from the corpus manifest")
        for part in parts:
            with tarfile.open(verified_part(storage, part), "r:") as tar:
                members = tar.getmembers()
                if (len(members) != len(part["files"]) or {m.name for m in members} != set(part["files"])
                        or any(not m.isfile() or m.issparse() for m in members)):
                    raise ValueError(f"Unexpected file inventory: {part['filename']}")
                for item in members:
                    output = stage / item.name
                    output.parent.mkdir(parents=True, exist_ok=True)
                    with tar.extractfile(item) as stream, output.open("xb") as target:
                        shutil.copyfileobj(stream, target)
        if sources:
            selected_files = {file for part in parts for file in part["files"]}
            for path, digest in file_digests(manifest).items():
                if path in selected_files and checksum(stage / path) != digest:
                    raise ValueError(f"Selected corpus file checksum differs: {path}")
            result = {"generation": generation, "groups": sorted(set(sources)), "parts": len(parts)}
            atomic_write(stage / "selection.json", result)
            suffix = "-selection-" + checksum(stage / "selection.json")
        else:
            result = {"generation": generation, **check(stage, parse_rdf=False)}
            suffix = ""
        target = destination / (generation + suffix)
        if target.exists():
            raise FileExistsError(target)
        stage.rename(target)
        if not sources:
            atomic_write(destination / "current.json", {"generation": generation})
    return result


def verified_part(storage, part):
    file = storage / part["filename"]
    if file.stat().st_size != part["bytes"] or checksum(file) != part["sha256"]:
        raise ValueError(f"Archive part checksum differs: {file.name}")
    return file


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    verbs = parser.add_subparsers(dest="verb", required=True)
    pack = verbs.add_parser("pack")
    pack.add_argument("corpus", type=Path)
    pack.add_argument("storage", type=Path)
    restore = verbs.add_parser("restore")
    restore.add_argument("index", type=Path)
    restore.add_argument("storage", type=Path)
    restore.add_argument("destination", type=Path)
    restore.add_argument("--source", action="append", default=[])
    args = parser.parse_args()
    result = (pack_parts(args.corpus, args.storage) if args.verb == "pack" else
              restore_parts(args.index, args.storage, args.destination, sources=args.source))
    print(json.dumps(result, sort_keys=True, indent=2))

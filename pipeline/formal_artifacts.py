"""Export or restore a checksum-verified corpus generation as a portable tar."""
import argparse
from hashlib import sha256
import json
from pathlib import Path, PurePosixPath
import re
import shutil
import tarfile
import tempfile

from pipeline.common import checksum, read
from pipeline.formal_library import atomic_write
from pipeline.formal_partitions import check, generation_path


def inventory(manifest):
    files = [manifest["catalog"], *manifest["rights"], manifest["navigation"]["rdf"],
             manifest["navigation"]["candidates"]]
    for source in manifest["sources"]:
        files.append(source["module_inventory"])
        for partition in source["partitions"]:
            files.extend(partition.values())
    paths = ["manifest.json", *(row["path"] for row in files)]
    if len(set(paths)) != len(paths):
        raise ValueError("Repeated corpus filename")
    for path in paths:
        relative = PurePosixPath(path)
        if relative.is_absolute() or ".." in relative.parts or relative.as_posix() != path or path == ".":
            raise ValueError(f"Invalid corpus filename: {path}")
    return sorted(paths)


def pack(corpus, storage):
    root = generation_path(corpus)
    manifest = root / "manifest.json"
    generation = checksum(manifest)
    paths = inventory(read(manifest))
    for path in paths:
        if (root / path).resolve() != root.resolve() / path or not (root / path).is_file():
            raise ValueError(f"Unexpected corpus entry: {path}")
    check(root, parse_rdf=False)
    storage.mkdir(parents=True, exist_ok=True)
    target = storage / f"{generation}.tar"
    with tempfile.TemporaryDirectory(dir=storage, prefix=".pack-") as tmp:
        archive = Path(tmp) / "corpus.tar"
        with tarfile.open(archive, "w", format=tarfile.PAX_FORMAT) as tar:
            for path in paths:
                file = root / path
                info = tarfile.TarInfo(path)
                info.size, info.mode = file.stat().st_size, 0o644
                with file.open("rb") as stream:
                    tar.addfile(info, stream)
        if target.exists():
            if checksum(archive) != checksum(target):
                raise ValueError(f"Conflicting archive for generation {generation}")
        else:
            archive.rename(target)
    return {"generation": generation, "archive_sha256": checksum(target), "files": len(paths),
            "bytes": target.stat().st_size}


def restore(archive, destination, generation, archive_sha256=None):
    if not re.fullmatch(r"[0-9a-f]{64}", generation):
        raise ValueError("Supply an exact generation manifest SHA-256")
    if archive_sha256 is not None and checksum(archive) != archive_sha256:
        raise ValueError("Archive checksum differs")
    destination.mkdir(parents=True, exist_ok=True)
    target = destination / generation
    with tempfile.TemporaryDirectory(dir=destination, prefix=".restore-") as tmp:
        stage = Path(tmp) / generation
        stage.mkdir()
        with tarfile.open(archive, "r:") as tar:
            member = tar.getmember("manifest.json")
            if not member.isfile() or member.size > 16 * 1024 * 1024:
                raise ValueError("Invalid archive manifest")
            with tar.extractfile(member) as stream:
                manifest = stream.read()
            if sha256(manifest).hexdigest() != generation:
                raise ValueError("Archive manifest differs from the pinned generation")
            expected = set(inventory(json.loads(manifest)))
            files = tar.getmembers()
            if {m.name for m in files} != expected or len(files) != len(expected) or not all(
                    m.isfile() and not m.issparse() for m in files):
                raise ValueError("Unexpected file inventory in corpus archive")
            for item in files:
                target_file = stage / item.name
                target_file.parent.mkdir(parents=True, exist_ok=True)
                with tar.extractfile(item) as source, target_file.open("xb") as output:
                    shutil.copyfileobj(source, output, length=1024 * 1024)
        stats = check(stage, parse_rdf=False)
        if target.exists():
            if checksum(target / "manifest.json") != generation:
                raise ValueError("Existing generation has a different manifest")
            check(target, parse_rdf=False)
        else:
            stage.rename(target)
        atomic_write(destination / "current.json", {"generation": generation})
    return {"generation": generation, **stats}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="op", required=True)
    export = commands.add_parser("pack")
    export.add_argument("corpus", type=Path)
    export.add_argument("storage", type=Path)
    recover = commands.add_parser("restore")
    recover.add_argument("archive", type=Path)
    recover.add_argument("destination", type=Path)
    recover.add_argument("--generation", required=True)
    recover.add_argument("--sha256")
    args = parser.parse_args()
    result = pack(args.corpus, args.storage) if args.op == "pack" else restore(
        args.archive, args.destination, args.generation, args.sha256)
    print(json.dumps(result, sort_keys=True, indent=2))

"""Plan and retrieve verified formal RDF shards for reviewed concepts."""
import argparse
from contextlib import closing
import json
from pathlib import Path
import shutil
import sqlite3
import tempfile
from urllib.parse import quote, urlsplit
from urllib.request import urlopen

from pipeline.common import C, checksum, read
from pipeline.formal_artifacts import inventory
from pipeline.formal_partitions import generation_path


def entries(manifest):
    inventory(manifest)
    files = [manifest["catalog"], *manifest["rights"], *(
        manifest["navigation"][key] for key in ("rdf", "candidates"))]
    for source in manifest["sources"]:
        files.append(source["module_inventory"])
        for shard in source["partitions"]:
            files.extend(shard.values())
    return {row["path"]: row for row in files}


def select(corpus, concepts):
    root = generation_path(corpus).resolve()
    manifest = read(root / "manifest.json")
    revisions = {(r["source"], r["revision"]): r for r in manifest["sources"]}
    modules, found = {}, {}
    paths = {manifest["navigation"]["rdf"]["path"]}
    with closing(sqlite3.connect((root / manifest["catalog"]["path"]).as_uri() + "?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        for id_ in concepts:
            concept = id_.removeprefix(str(C))
            witnesses = [dict(row) for row in db.execute("""
                SELECT d.source,d.revision,d.name,d.module,a.role FROM alignments a
                JOIN declarations d USING(source,revision,name)
                WHERE a.concept=? AND a.state='reviewed'
                ORDER BY d.source,d.revision,d.name,a.role
            """, (concept,))]
            found[concept] = witnesses
            for row in witnesses:
                key = (row["source"], row["revision"])
                source = revisions[key]
                if key not in modules:
                    details = source["module_inventory"]
                    node = root / details["path"]
                    if checksum(node) != details["sha256"]:
                        raise ValueError(f"Changed module inventory: {node}")
                    modules[key] = read(node)
                shard = modules[key][row["module"]].get("rdf_shard")
                if shard:
                    paths.add(shard)
                else:
                    prefix = ".".join(row["module"].split(".")[:2])
                    hits = [p["rdf"]["path"] for p in source["partitions"]
                            if p["rdf"]["path"].endswith(f"-{prefix}.nq.gz")]
                    if not hits:
                        raise ValueError(f"Missing shard index for {row['module']}")
                    paths.update(hits)
    known = entries(manifest)
    return {"generation": checksum(root / "manifest.json"), "concepts": found,
            "shards": [known[path] for path in sorted(paths)]}


def fetch(manifest_path, generation, mirror, paths, destination):
    if checksum(manifest_path) != generation:
        raise ValueError("Pinned generation differs from manifest")
    address = urlsplit(mirror)
    if address.username or address.password or address.query or address.fragment or not (
        address.scheme == "https" or
        address.scheme == "http" and address.hostname in {"localhost", "127.0.0.1", "::1"}
    ):
        raise ValueError("Use an HTTPS mirror or a local HTTP rehearsal")
    known = entries(read(manifest_path))
    paths = sorted(set(paths))
    destination = destination.resolve()
    for path in paths:
        if path not in known:
            raise ValueError(f"Path is absent from the pinned manifest: {path}")
        if (destination / path).resolve() != destination / path:
            raise ValueError(f"Mirror output path is a symlink: {path}")
    destination.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination, prefix=".fetch-") as directory:
        stage = Path(directory)
        for path in paths:
            target = stage / path
            target.parent.mkdir(parents=True, exist_ok=True)
            suffix = quote(f"{generation}/{path}", safe="/")
            with urlopen(mirror.rstrip("/") + "/" + suffix, timeout=60) as response, target.open("wb") as output:
                shutil.copyfileobj(response, output, length=1024 * 1024)
            if checksum(target) != known[path]["sha256"]:
                raise ValueError(f"Mirror checksum mismatch: {path}")
        for path in paths:
            target = destination / path
            target.parent.mkdir(parents=True, exist_ok=True)
            (stage / path).replace(target)
    return {"generation": generation, "retrieved": paths,
            "bytes": sum((destination / p).stat().st_size for p in paths)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    plan = commands.add_parser("plan")
    plan.add_argument("corpus", type=Path)
    plan.add_argument("--concept", action="append", required=True)
    mirror = commands.add_parser("fetch")
    mirror.add_argument("manifest", type=Path)
    mirror.add_argument("generation")
    mirror.add_argument("mirror")
    mirror.add_argument("destination", type=Path)
    mirror.add_argument("--path", action="append", required=True)
    args = parser.parse_args()
    print(json.dumps(select(args.corpus, args.concept) if args.command == "plan" else fetch(
        args.manifest, args.generation, args.mirror, args.path, args.destination), indent=2, ensure_ascii=False))

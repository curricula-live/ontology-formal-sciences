"""Install a bounded, reproducible native subset from a verified checkpoint restore.

No full-corpus index is required. Explicit paths and reviewed concepts/revisions
are deterministic. Use formal_archive_parts restore --source for missing inputs.
"""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import shutil
import tempfile

MIB = 1024 * 1024
BASE = "https://curricula.live/id/formal-sciences/concept/"


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def safe(root, name):
    rel = Path(name)
    if not name or rel.is_absolute() or ".." in rel.parts or "\\" in name:
        raise ValueError("Unsafe corpus path")
    path = root / rel
    if path.resolve() != root.resolve() / rel or path.is_symlink() or not path.is_file():
        raise ValueError("Missing or symbolic corpus input: " + name)
    return path


def verify(root, entry, compressed=False):
    path = safe(root, entry["path"])
    if path.stat().st_size > 64 * MIB or sha(path) != entry["sha256"]:
        raise ValueError("Corpus artifact differs from pin: " + entry["path"])
    if compressed:
        cap = entry["logical_bytes"]
        if not 0 <= cap <= 64 * MIB or path.stat().st_size != entry["bytes"]:
            raise ValueError("Invalid native artifact bounds")
        digest, size = hashlib.sha256(), 0
        with gzip.open(path, "rb") as stream:
            for chunk in iter(lambda: stream.read(MIB), b""):
                size += len(chunk)
                if size > cap:
                    raise ValueError("Native artifact exceeds logical bound")
                digest.update(chunk)
        if size != cap or digest.hexdigest() != entry["logical_sha256"]:
            raise ValueError("Native logical checksum mismatch")
    return path


def provision(corpus, generation, destination, shards=(), projection=None, projection_digest=None,
              concepts=(), revisions=(), require_revisions=()):
    manifest_path = safe(corpus, "manifest.json")
    if manifest_path.stat().st_size > MIB or sha(manifest_path) != generation:
        raise ValueError("Corpus generation mismatch")
    manifest = json.loads(manifest_path.read_bytes())
    if manifest["contract"] != "curricula.formal-corpus/v1":
        raise ValueError("Unsupported corpus contract")
    selected = set(shards)
    if concepts or revisions:
        if projection is None or not projection_digest:
            raise ValueError("Reviewed selection requires an explicit projection pin")
        pm = safe(projection, "manifest.json")
        if sha(pm) != projection_digest:
            raise ValueError("Projection manifest mismatch")
        meta = json.loads(pm.read_bytes())
        if meta["contract"] != "curricula.formal-consumption/v1" or meta["corpus_generation"] != generation:
            raise ValueError("Incompatible reviewed projection")
        reviewed = safe(projection, "reviewed.json")
        if reviewed.stat().st_size > 64 * MIB or sha(reviewed) != meta["artifacts"]["reviewed.json"]:
            raise ValueError("Reviewed artifact mismatch")
        data = json.loads(reviewed.read_bytes())
        wanted = set(revisions)
        for concept in concepts:
            iri = concept if concept.startswith(BASE) else BASE + concept
            hits = {a["revision_id"] for a in data["alignments"] if a["concept"] == iri and a["state"] == "reviewed"}
            if not hits:
                raise ValueError("No reviewed alignment for " + concept)
            wanted.update(hits)
        rows = {r["revision_id"]: r for r in data["declarations"]}
        if not wanted <= rows.keys():
            raise ValueError("Requested revision not in reviewed projection; select an explicit shard instead")
        selected.update(rows[id_]["declaration_shard"] for id_ in wanted)
    selected = sorted(selected)
    entries = {p["declarations"]["path"]: p for s in manifest["sources"] for p in s["partitions"]}
    if not 1 <= len(selected) <= 8 or any(path not in entries for path in selected):
        raise ValueError("Select 1–8 distinct manifest-listed shard pairs")
    navigation = manifest["navigation"]["rdf"]
    files = [navigation]
    declaration_count = 0
    for name in selected:
        part = entries[name]
        files.extend((part["declarations"], part["rdf"]))
        declaration_count += part["declarations"]["lines"]
    if declaration_count > 20000 or sum(f["logical_bytes"] for f in files) > 128 * MIB:
        raise ValueError("Selected native scope exceeds Java bounds")
    if destination.exists():
        raise FileExistsError(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".provision-", dir=destination.parent) as tmp:
        stage = Path(tmp) / "native"
        stage.mkdir()
        shutil.copyfile(manifest_path, stage / "manifest.json")
        for entry in [*manifest["rights"], *files]:
            path = verify(corpus, entry, entry in files)
            out = stage / entry["path"]
            out.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, out)
            verify(stage, entry, entry in files)
        targets = set(require_revisions)
        found = set()
        for name in selected:
            with gzip.open(stage / name, "rt", encoding="utf-8") as stream:
                for line in stream:
                    row = json.loads(line)
                    if row["revision_id"] in targets:
                        found.add(row["revision_id"])
        if found != targets:
            raise ValueError("Required native revisions absent from selected shards")
        if sha(stage / "manifest.json") != generation:
            raise ValueError("Corpus manifest changed during provisioning")
        stage.rename(destination)
    return {"generation": generation, "shards": selected, "declarations": declaration_count,
            "logical_bytes": sum(f["logical_bytes"] for f in files),
            "compressed_bytes": sum(f["bytes"] for f in files), "required_revisions_found": sorted(found),
            "identities": {f["path"]: f["sha256"] for f in files}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus", type=Path)
    parser.add_argument("generation")
    parser.add_argument("destination", type=Path)
    parser.add_argument("--shard", action="append", default=[])
    parser.add_argument("--projection", type=Path)
    parser.add_argument("--projection-digest")
    parser.add_argument("--concept", action="append", default=[])
    parser.add_argument("--revision", action="append", default=[])
    parser.add_argument("--require-revision", action="append", default=[])
    a = parser.parse_args()
    print(json.dumps(provision(a.corpus, a.generation, a.destination, a.shard, a.projection,
                               a.projection_digest, a.concept, a.revision, a.require_revision),
                     sort_keys=True, indent=2))


if __name__ == "__main__":
    main()

"""Capture the native evidence for a fixed semantic retrieval evaluation cohort."""
import argparse
from contextlib import ExitStack, closing
import gzip
import json
from pathlib import Path
import sqlite3

from pipeline.common import checksum, read, write
from pipeline.formal_partitions import generation_path


def sample(profile, sources, *, limit=3):
    cohort = read(profile)["cohort"]
    ids = [concept for concepts in cohort.values() for concept in concepts]
    if len(ids) != len(set(ids)):
        raise ValueError("Cohort concepts must be unique")
    catalogs = []
    with ExitStack() as stack:
        for corpus, queues in sources:
            root = generation_path(Path(corpus))
            queues = Path(queues)
            metrics = read(queues / "discovery.json")
            path = queues / metrics["canonical_candidates"]["path"]
            if metrics["generation"] != root.name or checksum(path) != metrics["canonical_candidates"]["sha256"]:
                raise ValueError(f"Discovery snapshot disagrees with its corpus: {queues}")
            with gzip.open(path, "rt", encoding="utf-8") as stream:
                rows = {row["concept"]: row for row in map(json.loads, stream) if row["concept"] in ids}
            if rows.keys() != set(ids):
                raise ValueError(f"Discovery snapshot lacks cohort concepts: {set(ids) - rows.keys()}")
            db = stack.enter_context(closing(sqlite3.connect(
                (root / "catalog.sqlite3").as_uri() + "?mode=ro", uri=True)))
            catalogs.append((metrics, rows, db))
        if len({metrics["canonical_sha256"] for metrics, _, _ in catalogs}) != 1:
            raise ValueError("Discovery snapshots use different canonical releases")

        cases = []
        for stratum, concepts in cohort.items():
            for cid in concepts:
                witnesses = {}
                for _, rows, db in catalogs:
                    for witness in rows[cid]["candidates"]:
                        identity = tuple(witness[k] for k in ("source", "revision", "name"))
                        fp, statement, doc = db.execute("""
                            SELECT fingerprint,statement,documentation FROM declarations
                            WHERE source=? AND revision=? AND name=?
                        """, identity).fetchone()
                        if fp != witness["fingerprint"]:
                            raise ValueError(f"Ranked witness changed: {identity}")
                        current = dict(witness, statement=statement, documentation=doc)
                        if identity not in witnesses or current["score"] > witnesses[identity]["score"]:
                            witnesses[identity] = current
                ranked = sorted(witnesses.values(), key=lambda x: (-x["score"], x["source"], x["name"]))
                row = catalogs[0][1][cid]
                cases.append(dict(concept=cid, stratum=stratum, label=row["label"], scheme=row["scheme"],
                                  candidates=ranked[:limit]))
    return {"profile_sha256": checksum(profile), "generations": [metrics["generation"] for metrics, _, _ in catalogs],
            "canonical_sha256": catalogs[0][0]["canonical_sha256"], "cases": cases}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--source", action="append", nargs=2, metavar=("CORPUS", "QUEUES"), required=True)
    args = parser.parse_args()
    write(args.output, sample(args.profile, args.source))

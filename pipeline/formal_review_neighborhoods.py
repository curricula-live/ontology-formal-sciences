"""Produce native review packets round-robin across selected disciplinary module families."""
import argparse
from collections import defaultdict
from contextlib import closing
from pathlib import Path
import sqlite3

from pipeline.common import checksum, read, write
from pipeline.formal_discovery import tokens

SCIENTIFIC = frozenset("correctness correct completeness complete soundness sound semantics transitive "
                       "simulation reduce reduction reduction decidable progress preservation "
                       "typing terminates language valuation represent bound complexity".split())


def packet(generation, profile):
    profiles = read(profile)
    result = {}
    with closing(sqlite3.connect((generation / "catalog.sqlite3").as_uri() + "?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        for area, patterns in profiles.items():
            candidates = defaultdict(list)
            modules = set()
            for pattern in patterns:
                for row in db.execute("""
                    SELECT source,revision,name,module,kind,statement,documentation,fingerprint,structure
                    FROM declarations WHERE module GLOB ? AND private=0 AND internal=0
                    AND kind IN ('definition','theorem','inductive','abbreviation')
                    AND (documentation IS NOT NULL OR structure=1)
                """, (pattern,)):
                    modules.add(row["module"])
                    if len(row["statement"]) > 1400:
                        continue
                    item = dict(row)
                    name = item["name"].rsplit(".", 1)[-1]
                    name_words = set(tokens(name))
                    item["review_priority"] = (
                        bool(item["structure"]) * 2 + bool(item["documentation"])
                        + len(SCIENTIFIC & (name_words | set(tokens((item["documentation"] or "")[:180]))))
                    )
                    candidates[item["module"]].append(item)
            chosen = {m: sorted(rows, key=lambda row: (-row["review_priority"], row["name"]))
                      for m, rows in candidates.items()}
            review_order = sorted(chosen, key=lambda m: (-chosen[m][0]["review_priority"], m))
            review = [chosen[m][index] for index in range(max(map(len, chosen.values()), default=0))
                      for m in review_order if len(chosen[m]) > index]
            result[area] = {"modules": sorted(modules), "review": review}
    return {"generation": checksum(generation / "manifest.json"), "profile_sha256": checksum(profile), "areas": result}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("generation", type=Path)
    parser.add_argument("profile", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    write(args.output, packet(args.generation.resolve(), args.profile))

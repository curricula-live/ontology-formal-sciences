"""Verify the Pass 6 evidence through the unchanged staging API."""
import argparse
import json
from pathlib import Path
from runpy import run_path

P5 = run_path(str(Path(__file__).with_name("smoke-final-pass5.py")))
SMOKE, ROOT = P5["SMOKE"], P5["ROOT"]


def pass6(base):
    result = P5["pass5"](base)
    request, require = SMOKE["request"], SMOKE["require"]
    cases = {"array-indexing": "school", "linear-search": "school", "binary-addition": "column-rule",
             "math-right-triangle": "school", "database-primary-key": "school", "dns-resolution": "school"}
    for slug, key in cases.items():
        rows = request(base, f"/concepts/{slug}/provenance", predicate=ROOT + "vocab/hasScientificCharacterisation")
        require(any(row["object"] == ROOT + f"article/pass6/{slug}/{key}" and row["source"] for row in rows),
                f"Missing Pass 6 article evidence: {slug}")
    rows = request(base, "/concepts/stack-pop/provenance",
                   predicate="https://curricula.live/ns/education#recommendedLearningContext")
    require(any(row["object"] == ROOT + "concept/stack-data-structure" and row["source"] for row in rows),
            "Missing explicitly recommended learning context")
    return result | {"pass6_article_records_verified": len(cases), "pass6_learning_context_verified": 1}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("java", "jar", "bundle", "rc6", "logs"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    ledger = Path(__file__).resolve().parents[1] / "reviews/approved/pass6/curriculum.json"
    placements = [(slug, src, section) for slug, src, section, kind, _ in json.loads(ledger.read_text())
                  if kind == "placement"]
    SMOKE["smoke"]([str(args.java), "-jar", str(args.jar)], args.bundle.resolve(),
                   args.rc6.resolve(), args.logs, extra_checks=pass6, additional_placements=placements)

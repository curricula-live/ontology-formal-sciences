"""Use the existing Java staging smoke and check new canonical science through HTTP."""
import argparse
from pathlib import Path
from runpy import run_path

SMOKE = run_path(str(Path(__file__).with_name("smoke-curriculum-pass2.py")))
BASE = "https://curricula.live/id/formal-sciences/"
CONCEPT = BASE + "concept/"
VOCAB = BASE + "vocab/"


def pass3(base):
    request = SMOKE["request"]
    require = SMOKE["require"]
    topics = ("dynamic-typing", "array-indexing", "stack-pop", "linear-search", "graph-closed-walk",
              "binary-numeral-system", "gate-not", "cpu", "sql-null", "dns-resolution",
              "mutual-exclusion-lock", "relu", "mean-absolute-error", "de-morgan-disjunction-law")
    links = (
        ("array-data-structure", "supportsOperation", "array-indexing"),
        ("stack-data-structure", "supportsOperation", "stack-pop"),
        ("gate-not", "implementsBooleanOperation", "logical-negation"),
        ("program-assignment", "canTarget", "program-variable"),
        ("binary-numeral", "interpretedIn", "binary-numeral-system"),
        ("graph-closed-walk", "specializes", "graph-walk"),
        ("dns-resolution", "uses", "dns-resource-record"),
        ("linear-search", "specializes", "opencs-c13317"),
    )
    for slug in topics:
        concept = request(base, "/concepts/by-iri", iri=CONCEPT + slug)
        require(concept["slug"] == slug, f"Pass 3 concept unavailable: {slug}")
        documentation = request(base, f"/concepts/{slug}/documentation")
        require(any(row["language"] == "en" and len(row["text"]) > 20 for row in documentation["definitions"]),
                f"Pass 3 English definition unavailable: {slug}")
    for slug, predicate, target in links:
        result = request(base, f"/concepts/{slug}/relationships", graph="asserted",
                         predicate=VOCAB + predicate)
        require(any(row["object"] == CONCEPT + target for row in result),
                f"Pass 3 scientific relationship unavailable: {slug}/{predicate}/{target}")
        supporting = request(base, f"/concepts/{slug}/provenance", predicate=VOCAB + predicate)
        require(any(row["object"] == CONCEPT + target and row["source"] for row in supporting),
                f"Pass 3 scientific citation unavailable: {slug}/{predicate}/{target}")
    inferred = request(base, "/concepts/graph-closed-walk/relationships", graph="inferred",
                       predicate=VOCAB + "specializes")
    require(not inferred, "An editorial hierarchy generated unapproved subtype inferences")
    return {"pass3_topics_with_definitions": len(topics), "pass3_relationships_with_citations": len(links)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("java", "jar", "bundle", "rc6", "logs"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    SMOKE["smoke"]([str(args.java), "-jar", str(args.jar)], args.bundle.resolve(),
                   args.rc6.resolve(), args.logs, extra_checks=pass3)

"""Re-run the prior immutable API checks and query the Pass 4 evidence projection."""
import argparse
from pathlib import Path
from runpy import run_path

PASS3 = run_path(str(Path(__file__).with_name("smoke-canonical-pass3.py")))
SMOKE = PASS3["SMOKE"]
ROOT = PASS3["BASE"]


def pass4(base):
    results = PASS3["pass3"](base)
    request, require = SMOKE["request"], SMOKE["require"]
    groups = {
        "program-object": "object-field",
        "tcp-header": "tcp-sequence-number",
        "multidimensional-array": "array-indexing",
        "number-integers": "number-rationals",
        "bitwise-and": "logical-conjunction",
        "binary-addition": "binary-numeral",
    }
    for slug, target in groups.items():
        relationships = request(base, f"/concepts/{slug}/relationships", graph="asserted")
        require(any(row["object"] == ROOT + "concept/" + target for row in relationships),
                f"Pass 4 relationship missing: {slug} {target}")
        definitions = request(base, f"/concepts/{slug}/documentation")["definitions"]
        require(any(row["language"] == "en" and len(row["text"]) > 20 for row in definitions),
                f"Pass 4 definition missing: {slug}")
    profiles = {
        "tcp-source-port": "rfc9293-layout",
        "tree-root": "connected-rooted-tree",
        "algorithm-prefix-sum": "bounded-variant",
        "number-naturals": "included-in-number-rationals",
        "logic-absorption-law": "or-absorption",
        "classification-recall": "positive-denominator",
    }
    for slug, profile in profiles.items():
        provenance = request(base, f"/concepts/{slug}/provenance",
                             predicate=ROOT + "vocab/hasScientificCharacterisation")
        require(any(row["object"] == ROOT + f"article/pass4/{slug}/{profile}" and row["source"]
                    and row["identifier"] for row in provenance), f"Scoped article record unavailable: {slug}/{profile}")
    return results | {"pass4_topics_with_definition_and_relation": len(groups),
                      "pass4_characterisations_with_source": len(profiles)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("java", "jar", "bundle", "rc6", "logs"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    SMOKE["smoke"]([str(args.java), "-jar", str(args.jar)], args.bundle.resolve(),
                   args.rc6.resolve(), args.logs, extra_checks=pass4)

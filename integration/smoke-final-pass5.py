"""Verify foundation, scientific and article evidence against the same staged release."""
import argparse
from pathlib import Path
from runpy import run_path

PASS4 = run_path(str(Path(__file__).with_name("smoke-scientific-pass4.py")))
SMOKE = PASS4["SMOKE"]
ROOT = PASS4["ROOT"]


def pass5(base):
    result = PASS4["pass4"](base)
    request, require = SMOKE["request"], SMOKE["require"]
    checks = [
        ("sql-stmt-create-table", "canProduce", "database-table"),
        ("algo-euclidean", "uses", "divisibility-remainder"),
        ("program-string-concatenation", "hasOperandType", "programming-string"),
        ("hw-touchscreen", "specializes", "hw-io-device"),
        ("tcp-flag-ack", "canTarget", "tcp-acknowledgment-number"),
        ("standard-sparql", "hasOperandType", "rdf-dataset"),
        ("math-parallel-lines", None, None),
        ("binary-range-signed", "canDescribe", "twos-complement"),
    ]
    for slug, predicate, target in checks:
        doc = request(base, f"/concepts/{slug}/documentation")
        require(any(row["language"] == "en" and len(row["text"]) > 20 for row in doc["definitions"]),
                f"Pass 5 definition missing: {slug}")
        if predicate:
            edges = request(base, f"/concepts/{slug}/relationships", graph="asserted",
                            predicate=ROOT + "vocab/" + predicate)
            require(any(item["object"] == ROOT + "concept/" + target for item in edges),
                    f"Pass 5 relationship missing: {slug} {target}")
    cases = {"algo-euclidean": "variant-contract", "math-int-square-root": "inequality-specification",
             "sql-clause-where": "three-valued-filter", "binary-range-signed": "verified-width-8",
             "unit-kibibyte": "binary-factor"}
    for slug, key in cases.items():
        witnesses = request(base, f"/concepts/{slug}/provenance",
                            predicate=ROOT + "vocab/hasScientificCharacterisation")
        require(any(row["object"] == ROOT + f"article/pass5/{slug}/{key}" and row["source"]
                    and row["identifier"] for row in witnesses), f"Pass 5 scoped article not discoverable: {slug}/{key}")
    return result | {"pass5_concept_definitions": len(checks), "pass5_typed_relationships": sum(bool(x[1]) for x in checks),
                     "pass5_article_evidence": len(cases)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("java", "jar", "bundle", "rc6", "logs"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    SMOKE["smoke"]([str(args.java), "-jar", str(args.jar)], args.bundle.resolve(),
                   args.rc6.resolve(), args.logs, extra_checks=pass5)

"""Publish original scoped characterisations and checked finite encoding examples."""
import argparse
from pathlib import Path

from rdflib import Literal, URIRef
from rdflib.namespace import DCTERMS

from pipeline.common import BASE, C, read
from pipeline.curate.profiles_pass4 import export, publish_entries
from pipeline.reconcile_pass5 import LEDGER

ARTICLE = BASE + "article/pass5/"
RULE = ARTICLE + "rule/finite-bit-encoding-range-v1"
FIXTURES = ("binary-range-signed", "algo-euclidean", "math-int-square-root",
            "predicate-tree", "sql-clause-where", "unit-kibibyte")


def encoding_words(width, signed):
    if type(width) is not int or not 1 <= width <= 12 or type(signed) is not bool:
        raise ValueError("This enumeration rule uses explicitly bounded integer widths 1 through 12.")
    domain = range(1 << width)
    pivot = 1 << (width - 1)
    return {value - (1 << width) if signed and value >= pivot else value for value in domain}


def make_entry(slug, key, kind, title, source, scope, claim_scope, **fields):
    return {"conceptIri": str(C[slug]), "id": ARTICLE + slug + "/" + key, "kind": kind, "title": title,
            "sourceIri": source, "scopeNote": scope, "claimScope": claim_scope, "language": "en", **fields}


def range_entries():
    reference = "https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.2.1"
    for signed in (False, True):
        slug = "binary-range-signed" if signed else "binary-range-unsigned"
        notation = "two's-complement" if signed else "unsigned"
        for width in (2, 4, 8):
            lower = -(1 << (width - 1)) if signed else 0
            upper = (1 << (width - int(signed))) - 1
            if encoding_words(width, signed) != set(range(lower, upper + 1)):
                raise ValueError("Claimed interval differs from the computed encoding values")
            key = f"verified-width-{width}"
            witness = ARTICLE + slug + "/" + key + "/enumeration"
            premise = {
                "assertionIri": witness,
                "text": f"Computed all {1 << width} words using {notation} decoding, then compared the result with every integer from {lower} through {upper}.",
            }
            yield make_entry(slug, key, "proposition", f"Values of {width}-bit {notation} words", reference,
                             f"Exactly {width} bits, fixed-width base-two decoding.",
                             "conditional", text=f"The representable integers run from {lower} through {upper}, inclusive.",
                             variableDomains={"width": [width], "signed": [signed]},
                             derivation={"status": "checked", "ruleIri": RULE,
                                         "ruleLabel": "Finite bit-word range enumeration", "premises": [premise]})


def records():
    yield from range_entries()
    for row in read(LEDGER / "characterisations.json"):
        yield make_entry(row["concept"], row["key"], row["kind"], row["title"], row["source"], row["scope"],
                         row["claimScope"], **{key: row[key] for key in ("text", "expression", "conditions", "legacy")
                                                if key in row})


def publish(graph, provenance):
    provenance.add((URIRef(RULE), DCTERMS.description, Literal(
        "Enumerate all words for an explicit width up to twelve, decode with the named convention, and compare the complete finite value set with the claimed interval.")))
    return publish_entries(graph, provenance, records(), witness_rules={RULE}, rule_count=1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("canonical", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    export(args.canonical, args.output, fixture_topics=FIXTURES)


if __name__ == "__main__":
    main()

"""Inventory representative Java article coverage in the pinned Pass 5 RDF."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys

from rdflib import Dataset, RDF, SKOS, URIRef
from rdflib.namespace import DCTERMS, PROV

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pipeline.common import C, G, V, checksum, write
from pipeline.curate.relations import statement_for
from pipeline.package_check import verify
from pipeline.pass4_delta import EXCLUDED

COMMIT = "142ca76e5724038ca253505d09e55bf6553ac90b"
MANIFEST = "c8c2b05dc3d52135a9defdc4fe3393ee91942b7416efaa32bd053930b9969110"
PLACEMENT = URIRef("https://curricula.live/ns/education#curriculumMapping")
TOPICS = {
    "Binary search": ("binary-search",),
    "Euclidean algorithm": ("algo-euclidean",),
    "Breadth-first search": ("breadth-first-search",),
    "Depth-first search": ("depth-first-search",),
    "Stack": ("stack-data-structure", "stack-pop"),
    "Program variable": ("program-variable",),
    "Boolean algebra": ("boolean-algebra",),
    "Signed binary representation": ("twos-complement", "binary-range-signed"),
    "Set operations": ("set-union", "set-intersection", "set-difference"),
    "Natural number": ("ontomath-pro-e2119", "number-naturals"),
    "Real number": ("ontomath-pro-e2116", "number-reals"),
    "Pythagorean theorem": ("math-pythagorean-theorem",),
    "Conditional probability": ("conditional-probability",),
}


def record(concept, node, value, provenance):
    entry = json.loads(str(value))
    source = URIRef(entry["sourceIri"])
    witness = statement_for((concept, V.hasScientificCharacterisation, node))
    trace = entry.get("derivation", {})
    premises = [
        {"assertionIri": premise["assertionIri"],
         "resolved": (node, PROV.wasDerivedFrom, URIRef(premise["assertionIri"])) in provenance
         and ((URIRef(premise["assertionIri"]), RDF.type, RDF.Statement) in provenance
              or provenance.value(URIRef(premise["assertionIri"]), DCTERMS.description) is not None)}
        for premise in trace.get("premises", [])
    ]
    statements = [entry, *entry.get("conditions", []), *trace.get("premises", [])]
    return {
        "id": str(node), "kind": entry["kind"], "title": entry["title"],
        "claimScope": entry["claimScope"], "reviewState": entry["reviewState"],
        "sourceIri": str(source),
        "sourceResolved": ((node, DCTERMS.source, source) in provenance
                           and (witness, DCTERMS.source, source) in provenance),
        "hasExpression": any("expression" in item for item in statements),
        "hasDelimitedTex": any(r"\(" in item.get("text", "") or r"\[" in item.get("text", "") for item in statements),
        "conditionRoles": [item["role"] for item in entry.get("conditions", [])],
        "derivationStatus": trace.get("status"), "ruleIri": trace.get("ruleIri"), "premises": premises,
    }


def inventory(slug, asserted, inferred, provenance, canonical):
    concept = C[slug]
    if concept not in canonical:
        return {"slug": slug, "conceptIri": str(concept), "gaps": ["canonicalIdentity"]}
    definitions = sorted(
        [{"language": text.language, "provenanceIri": str(witness) if sources else None, "sourceIris": sources}
         for text in asserted.objects(concept, SKOS.definition)
         for witness in [statement_for((concept, SKOS.definition, text))]
         for sources in [sorted(map(str, provenance.objects(witness, DCTERMS.source)))]],
        key=lambda item: (item["language"] or "", item["provenanceIri"] or ""),
    )
    relations = []
    for direction, triples in (("outgoing", asserted.triples((concept, None, None))),
                               ("incoming", asserted.triples((None, None, concept)))):
        for s, p, o in triples:
            if s != o and s in canonical and o in canonical and str(p).startswith(str(V)) and p not in EXCLUDED:
                witness = statement_for((s, p, o))
                sources = sorted(map(str, provenance.objects(witness, DCTERMS.source)))
                relations.append({
                    "direction": direction, "predicateIri": str(p), "conceptIri": str(o if s == concept else s),
                    "provenanceIri": str(witness) if sources else None, "sourceIris": sources,
                })
    relations.sort(key=lambda row: (row["direction"], row["predicateIri"], row["conceptIri"]))
    entries = [
        record(concept, node, value, provenance)
        for node in sorted(provenance.objects(concept, V.hasScientificCharacterisation))
        for value in provenance.objects(node, V.scientificArticleEntry)
    ]
    placements = [
        {"locatorIri": str(provenance.value(placement, RDF.object)), "evidenceIri": str(placement),
         "sourceIri": str(provenance.value(placement, DCTERMS.source)),
         "label": str(provenance.value(placement, DCTERMS.identifier))}
        for placement in sorted(provenance.subjects(RDF.subject, concept))
        if (placement, RDF.predicate, PLACEMENT) in provenance
        and (placement, RDF.type, RDF.Statement) in provenance
        and provenance.value(placement, DCTERMS.source) is not None
    ]
    earlier_characterisations = [
        {"id": str(node), "kind": str(provenance.value(node, DCTERMS.type)),
         "title": str(provenance.value(node, DCTERMS.title)),
         "sourceIri": str(provenance.value(node, DCTERMS.source))}
        for node in sorted(provenance.subjects(DCTERMS.subject, concept))
        if str(provenance.value(node, DCTERMS.type)) in {"editorial-algorithm-variant", "checked-finite-boolean"}
    ]
    notations = sorted(map(str, asserted.objects(concept, SKOS.notation)))
    symbols = sorted(map(str, asserted.objects(concept, V.containsSymbol)))
    gaps = []
    if not definitions:
        gaps.append("canonicalDefinition")
    elif not any(item["sourceIris"] for item in definitions):
        gaps.append("canonicalDefinitionSource")
    if not relations:
        gaps.append("typedScientificRelationship")
    if not notations and not symbols and not any(item["hasExpression"] or item["hasDelimitedTex"] for item in entries):
        gaps.append("structuredMathematicalExpressionOrNotation")
    if not placements:
        gaps.append("curriculumPlacement")
    if not entries:
        gaps.append("structuredCharacterisation")
    if entries and not any(item["reviewState"] == "published-reviewed" for item in entries):
        gaps.append("structuredCharacterisationPublicationApproval")
    return {
        "slug": slug, "conceptIri": str(concept),
        "label": next((str(term) for term in asserted.objects(concept, SKOS.prefLabel)
                       if term.language == "en"), slug),
        "canonicalDefinitions": definitions, "assertedScientificRelationships": relations,
        "assertedBroaderConcepts": sorted(map(str, asserted.objects(concept, SKOS.broader))),
        "derivedBroaderConcepts": sorted(map(str, inferred.objects(concept, SKOS.broaderTransitive))),
        "notations": notations, "symbolIris": symbols,
        "curriculumPlacements": placements, "structuredRecords": entries,
        "earlierProvenanceOnlyCharacterisations": earlier_characterisations, "gaps": gaps,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("canonical", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    verify(args.canonical, MANIFEST)
    data = Dataset()
    data.parse(args.canonical / "formal-sciences.nq", format="nquads")
    asserted, inferred, provenance = (data.graph(name) for name in (G.asserted, G.inferred, G.provenance))
    canonical = set(asserted.subjects(RDF.type, SKOS.Concept))
    topics = [{"requestedTopic": topic, "concepts": [
        inventory(slug, asserted, inferred, provenance, canonical) for slug in slugs
    ]} for topic, slugs in TOPICS.items()]
    entries = [json.loads(str(value)) for value in provenance.objects(None, V.scientificArticleEntry)]
    write(args.output, {
        "profile": "curricula-scientific-article-gap-report/v1",
        "publication": {"sourceCommit": COMMIT, "manifestSha256": checksum(args.canonical / "manifest.json"),
                        "conceptCount": len(canonical), "structuredRecordCount": len(entries),
                        "conceptsWithStructuredRecords": len({entry["conceptIri"] for entry in entries}),
                        "structuredRecordReviewStates": Counter(entry["reviewState"] for entry in entries),
                        "productionActivationApproval": "not-present-in-staging-receipt"},
        "scope": {"curriculum": "Sourced placement statements reified in the pinned publication provenance.",
                  "mathematics": "Structured expressions, notation and delimited TeX. Mathematical prose is possible in records flagged as gaps.",
                  "evidence": "Locally resolved RDF source and premise identifiers."},
        "topics": topics,
    })


if __name__ == "__main__":
    main()

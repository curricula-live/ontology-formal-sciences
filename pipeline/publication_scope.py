"""Rights-driven exclusions applied at the public RDF publication boundary."""
from pipeline.common import C, ROOT, V, read

POLICY = read(ROOT / "reviews/quality/source-rights.json")
EXCLUDED_RELATION_PROFILES = frozenset(POLICY["excluded_relation_profiles"])
EXCLUDED_FORMAL_PROPERTY_SOURCES = frozenset(POLICY["excluded_formal_property_sources"])
EXCLUDED_PASSAGE_CORPORA = frozenset(POLICY["excluded_passage_corpora"])
WITHHELD_DEPENDENT_CLAIMS = tuple(
    (row["source"], row["declaration"], tuple(row["triple"]), row["reason"])
    for row in POLICY["withheld_dependent_claims"]
)

WITHHELD_ASSERTIONS = tuple(
    (row["source"], row["declaration"], (C[row["triple"][0]], V[row["triple"][1]], C[row["triple"][2]]), row["reason"])
    for row in POLICY["withheld_dependent_claims"]
    if row["source"] in (EXCLUDED_PASSAGE_CORPORA | EXCLUDED_FORMAL_PROPERTY_SOURCES)
)

def remove_withheld_assertions(graph):
    removed = []
    for source, declaration, triple, reason in WITHHELD_ASSERTIONS:
        if triple in graph:
            graph.remove(triple)
            removed.append({"source": source, "declaration": declaration,
                            "triple": [str(term).rsplit("/", 1)[-1] for term in (triple[0], triple[1], triple[2])],
                            "reason": reason})
    return removed

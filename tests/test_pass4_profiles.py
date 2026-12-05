import pytest
from rdflib import Graph

from pipeline.common import C, V
from pipeline.curate.profiles_pass4 import boolean_propositions, inclusion_proposition, static_entries


def test_set_inclusion_requires_ordered_asserted_premises():
    graph = Graph()
    chain = ("number-naturals", "number-integers", "number-rationals")
    with pytest.raises(ValueError, match="No recorded"):
        inclusion_proposition(chain, graph)
    for left, right in zip(chain, chain[1:]):
        graph.add((C[left], V.includedIn, C[right]))
    entry = inclusion_proposition(chain, graph)
    assert len({p["assertionIri"] for p in entry["derivation"]["premises"]}) == 2
    assert (C[chain[0]], V.includedIn, C[chain[-1]]) not in graph
    with pytest.raises(ValueError, match="non-circular"):
        inclusion_proposition(chain + (chain[0],), graph)
    with pytest.raises(ValueError, match="No recorded"):
        inclusion_proposition(chain[::-1], graph)


def test_scoped_records_cover_complete_fixed_header_and_boolean_domains():
    records = list(static_entries())
    widths = [item["properties"]["fieldWidthBits"] for item in records if "properties" in item]
    assert len(widths) == 10 and sum(widths) == 160
    for proposition in boolean_propositions():
        witnesses = {item["assertionIri"] for item in proposition["derivation"]["premises"]}
        assert len(witnesses) == 2 ** len(proposition["variableDomains"])

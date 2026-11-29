from rdflib import Dataset, Graph, RDF, SKOS, URIRef
from rdflib.namespace import DCTERMS, PROV
import pytest

from pipeline.common import C, G, ROOT, V, checksum, read
from pipeline.curate.formal_semantics import apply, formal_alignments, load
from pipeline.curate.relations import statement_for
from pipeline.formal import revision_id


def test_compiled_evidence_binds_reviewed_scientific_relationships():
    release = Dataset()
    release.parse(ROOT / "dist/formal-sciences.nq", format="nquads")
    assertions, provenance = [release.graph(G[k]) for k in ("asserted", "provenance")]
    ledger, evidence = load()
    for row in ledger["concepts"]:
        assert (C[row["id"]], V.hasScientificRole, V[row["role"]]) in assertions
    for edge in ledger["relationships"]:
        s, label, o = edge["statement"]
        predicate = SKOS.related if label == "skos:related" else V[label]
        triple = (C[s], predicate, C[o])
        assert triple in assertions
        record = evidence[tuple(edge["ref"])]
        revision = URIRef(revision_id(record["source"], record["revision"], record["name"]))
        statement = statement_for(triple)
        assert (statement, PROV.wasDerivedFrom, revision) in provenance
        assert (statement, DCTERMS.source, URIRef(record["url"])) in provenance
    assert (C["finite-state-nondeterministic-buchi-automaton"], V.recognizesExactly,
            C["omega-regular-language"]) in assertions
    assert (C["buchi-automaton"], V.recognizesExactly, C["omega-regular-language"]) not in assertions
    assert (C["replica-linearizability"], V.guarantees, C["causal-consistency"]) not in assertions
    assert (C["replica-linearizability"], V.guarantees, C["causal-consistency"]) not in release.graph(G.inferred)
    assert all(state in {r["state"] for r in formal_alignments()}
               for state in ("reviewed", "candidate", "rejected"))


def test_duplicate_canonical_identity_rejected():
    graph = Graph().parse(ROOT / "dist/formal-sciences.ttl")
    with pytest.raises(ValueError, match="Duplicate concept"):
        apply(graph, Graph())


def test_sealed_profiles_are_reproducible():
    manifest = read(ROOT / "dist/manifest.json")["quality"]["formal_semantic_expansion"]
    assert manifest["decisions_sha256"] == checksum(ROOT / "formal/semantic-expansion.json")
    assert manifest["evidence_sha256"] == checksum(ROOT / "formal/semantic-evidence.json")
    assert len({(r["concept"], r["source"], r["name"]) for r in formal_alignments()}) == len(list(formal_alignments()))

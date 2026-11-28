import json
import gzip

from rdflib import Dataset, RDF, SKOS, URIRef
from rdflib.namespace import DCTERMS

from pipeline.common import BASE, C, ROOT, V
from pipeline.formal import (
    ALIGNMENT_GRAPH,
    ASSERTED_GRAPH,
    PILOT,
    PROVENANCE_GRAPH,
    check,
)


def corpus():
    dataset = Dataset()
    data = gzip.decompress((PILOT / "formal-knowledge.nq.gz").read_bytes()).decode()
    dataset.parse(data=data, format="nquads")
    return dataset


def test_formal_pilot_inventory_and_artifacts_reconcile():
    manifest = check()
    assert manifest["declarations"] == 551
    assert sum(row["discovered"] for row in manifest["sources"].values()) == 551
    for row in manifest["sources"].values():
        assert row["discovered"] == row["imported"] + row["excluded"] + row["failed"]
    assert manifest["graph_statistics"]["alignments"] == {
        "candidate": 1, "rejected": 1, "reviewed": 4,
    }


def test_formal_identity_separates_concept_source_and_revision():
    rows = [json.loads(line) for line in (PILOT / "declarations.jsonl").read_text().splitlines()]
    gcd = next(row for row in rows if row["name"] == "Nat.gcd")
    assert gcd["source"] == "lean-core"
    assert gcd["stable_id"].endswith("/lean-core/declaration/Nat.gcd")
    assert "/revision/611c117bfaf7b7ae1cfcf246ce6fba31e8f509e9/" in gcd["revision_id"]
    assert gcd["stable_id"] != gcd["revision_id"]
    assert gcd["stable_id"] != str(C["greatest-common-divisor"])
    assert gcd["body_available"] and gcd["body_fingerprint"]


def test_formal_declarations_do_not_pollute_canonical_skos_profile():
    dataset = corpus()
    asserted = dataset.graph(ASSERTED_GRAPH)
    declarations = set(asserted.subjects(RDF.type, V.FormalDeclaration))
    assert len(declarations) == 551
    assert not declarations & set(asserted.subjects(RDF.type, SKOS.Concept))
    assert not any(str(subject).startswith(BASE + "concept/") for subject in declarations)
    semantic_predicates = {SKOS.broader, SKOS.exactMatch, V.uses, V.solves}
    assert not any(predicate in semantic_predicates for _, predicate, _ in asserted)


def test_dependency_families_and_external_targets_are_explicit():
    dataset = corpus()
    asserted = dataset.graph(ASSERTED_GRAPH)
    lrat_sound = URIRef(
        BASE + "formal/lean-std/revision/611c117bfaf7b7ae1cfcf246ce6fba31e8f509e9/"
        "declaration/Std.Tactic.BVDecide.LRAT.check_sound"
    )
    assert set(asserted.objects(lrat_sound, V.formalProofDependsOn))
    assert set(asserted.objects(lrat_sound, V.formalTypeDependsOn))
    assert set(asserted.subjects(RDF.type, V.ExternalFormalReference))


def test_reviewed_candidate_and_rejected_alignments_remain_distinct():
    dataset = corpus()
    alignments = dataset.graph(ALIGNMENT_GRAPH)
    provenance = dataset.graph(PROVENANCE_GRAPH)
    tree_map = URIRef(BASE + "formal/lean-std/declaration/Std.TreeMap")
    helper = URIRef(BASE + "formal/lean-std/declaration/Std.TreeMap._auto_1")
    assert (C["ordered-map-data-structure"], V.hasFormalization, tree_map) in alignments
    assert (C["binary-search-tree"], V.candidateFormalization, tree_map) in alignments
    assert (C["ordered-map-data-structure"], V.hasFormalization, helper) not in alignments
    states = {str(value) for value in provenance.objects(None, DCTERMS.type)}
    assert {"reviewed", "candidate", "rejected"} <= states


def test_source_registry_and_disciplinary_matrix_are_explicit():
    candidates = json.loads((ROOT / "formal/candidate-sources.json").read_text())
    matrix = json.loads((ROOT / "formal/coverage-matrix.json").read_text())
    source_ids = {row["id"] for row in candidates["sources"]}
    assert {"mathlib4", "cslib", "lean-core-std"} <= source_ids
    required_areas = {
        "number theory", "algebra", "geometry and topology", "analysis",
        "probability", "combinatorics", "category theory", "set theory",
        "foundations", "algorithms", "data structures",
        "automata and formal languages", "complexity theory",
        "programming languages and semantics", "compilers", "type systems",
        "program verification", "concurrent and distributed systems",
        "databases", "cryptography", "computer security",
        "computer architecture", "networks", "operating systems",
        "automated reasoning, SAT, and SMT", "machine learning theory",
    }
    assert {row["area"] for row in matrix["areas"]} == required_areas
    for row in matrix["areas"]:
        assert set(row["candidate_sources"] + row["planned_sources"]) <= source_ids
        assert row["imported_declaration_proxy"] >= 0
        assert row["reviewed_canonical_alignments"] >= 0
        assert row["gaps"]

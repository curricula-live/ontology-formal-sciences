"""Verify the second curriculum publication against the pinned Pass 1 package."""

import argparse
from collections import Counter
from pathlib import Path

from rdflib import Dataset, Graph, RDF, SKOS
from rdflib.namespace import DCTERMS

from pipeline.common import C, G, read, write
from pipeline.curate.curriculum import EDUCATION, apply
from pipeline.curate.relations import statement_for
from pipeline.formal_requalify import require
from pipeline.package_check import verify

PASS1 = "15307babda154b7ce7f3589db57b6285186c9a602d0fa57fe4e7a6bd31a4f738"


def verify_delta(baseline, candidate):
    verify(baseline, PASS1)
    verify(candidate)
    old, new = Dataset(), Dataset()
    old.parse(baseline / "formal-sciences.nq", format="nquads")
    new.parse(candidate / "formal-sciences.nq", format="nquads")
    before, after = set(old.quads()), set(new.quads())
    removed, added = before - after, after - before
    topic, former, parent = C["ontomath-pro-e2114"], C["number-theory"], C.mathematics
    require(removed == {(topic, SKOS.broader, former, G.asserted),
                        (former, SKOS.narrower, topic, G.inferred)}, "Unexpected removals from Pass 1")
    require({quad for quad in added if quad[-1] != G.provenance}
            == {(topic, SKOS.broader, parent, G.asserted),
                (parent, SKOS.narrower, topic, G.inferred)}, "Unexpected asserted or inferred delta")

    generated = Graph()
    counts = apply(new.graph(G.asserted), generated)
    require(set(generated) <= set(new.graph(G.provenance)), "Missing curriculum facts or evidence")
    provenance = new.graph(G.provenance)
    placement_records = set(provenance.subjects(RDF.predicate, EDUCATION.curriculumMapping))
    require(placement_records == set(generated.subjects(RDF.predicate, EDUCATION.curriculumMapping)),
            "Unexpected curriculum placement witnesses")
    new_parent_evidence = statement_for((topic, SKOS.broader, parent))
    require((new_parent_evidence, DCTERMS.source, None) in provenance, "Missing Number revision evidence")
    prior, current = (read(path / "manifest.json")["rights"] for path in (baseline, candidate))
    for field in ("public_exclusions", "withheld_dependent_claims"):
        require(prior[field] == current[field], f"Publication rights scope changed: {field}")
    return counts | {"added_by_graph": dict(Counter(str(row[-1]) for row in added)),
                     "removed_by_graph": dict(Counter(str(row[-1]) for row in removed)),
                     "taxonomy_evidence_assertions": 1,
                     "taxonomy": {"concept": str(topic), "former_parent": str(former), "parent": str(parent)}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("baseline", "candidate", "report"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    write(args.report, verify_delta(args.baseline, args.candidate))

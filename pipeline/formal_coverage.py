"""Summarize native module evidence for the existing disciplinary coverage matrix."""
from collections import Counter
from contextlib import closing
import argparse
import json
from pathlib import Path
import sqlite3

from rdflib import Graph

from pipeline.common import C, ROOT, V, checksum, read
from pipeline.formal_partitions import CANONICAL, generation_path

# Module prefixes are subject proxies. A module and its declarations may
# appear in more than one row of the disciplinary matrix.
TOPICS = {
    "number theory": ("Mathlib.NumberTheory", "Mathlib.Data.Nat.Prime", "Init.Data.Nat.Gcd"),
    "algebra": ("Mathlib.Algebra", "Mathlib.GroupTheory", "Mathlib.LinearAlgebra", "Mathlib.RingTheory"),
    "geometry and topology": ("Mathlib.Geometry", "Mathlib.Topology"),
    "analysis": ("Mathlib.Analysis", "Mathlib.MeasureTheory"),
    "probability": ("Mathlib.Probability", "Cslib.Probability"),
    "combinatorics": ("Mathlib.Combinatorics",),
    "category theory": ("Mathlib.CategoryTheory", "Mathlib.Algebra.Category"),
    "set theory": ("Mathlib.SetTheory", "Mathlib.Data.Set", "Mathlib.Order", "Metamath.Set"),
    "foundations": ("Init.Prelude", "Mathlib.Logic", "Cslib.Foundations", "Cslib.Logics"),
    "proof theory": ("Metamath.Set", "Smt.Reconstruct"),
    "algorithms": ("Init.Data.List.Sort", "Cslib.Algorithms", "Mathlib.Combinatorics.SimpleGraph"),
    "data structures": ("Std.Data", "Mathlib.Data.Finset", "Cslib.Foundations.Data"),
    "automata and formal languages": ("Cslib.Computability.Automata", "Cslib.Computability.Languages",
                                     "Mathlib.Computability.DFA", "Mathlib.Computability.NFA",
                                     "Mathlib.Computability.Language", "Mathlib.Computability.RegularExpressions"),
    "complexity theory": ("Cslib.Complexity", "Cslib.Computability.Circuit",
                          "Cslib.Algorithms.Lean.Query"),
    "programming languages and semantics": ("Cslib.Languages", "Cslib.Foundations.Semantics"),
    "compilers": ("Lean.Compiler", "Cslib.Languages"),
    "type systems": ("Cslib.Languages.LambdaCalculus", "Cslib.Languages.SystemF", "Lean.Meta"),
    "program verification": ("Cslib.Foundations.Semantics", "Std.Do", "Cslib.Languages"),
    "concurrent and distributed systems": ("Cslib.Computability.Distributed", "Cslib.Languages.CCS",
                                          "Cslib.Algorithms.StatefulProcesses"),
    "databases": (),
    "cryptography": ("Cslib.Crypto", "Cslib.Algorithms.StatefulProcesses.DiffieHellman"),
    "computer security": ("Cslib.Crypto",),
    "computer architecture": ("Std.Tactic.BVDecide.Bitblast", "Cslib.Computability.Circuit"),
    "networks": ("Cslib.Computability.Distributed",),
    "operating systems": (),
    "automated reasoning, SAT, and SMT": ("Std.Tactic.BVDecide", "Std.Sat", "Lean.Meta.Tactic.Grind",
                                         "Smt.Reconstruct", "Smt.Preprocess", "Smt.Translate"),
    "machine learning theory": ("Cslib.MachineLearning", "Mathlib.Analysis.Convex"),
    "computability and decidability": ("Mathlib.Computability", "Cslib.Computability.Machines",
                                       "TCSlib.Programs.WordRAM"),
    "graph algorithms and graph theory": ("Mathlib.Combinatorics.SimpleGraph", "TCSlib.GraphTheory.Kruskal"),
    "term rewriting": ("Mathlib.Logic.Relation", "Cslib.Foundations.Relation",
                       "Cslib.Languages.LambdaCalculus"),
    "information and coding theory": ("Mathlib.InformationTheory", "Mathlib.Combinatorics.Coding",
                                      "TCSlib.ErrorCorrectingCodes", "TCSlib.InformationTheory"),
    "numerical and scientific computation": ("Mathlib.Numerics", "Mathlib.Analysis.Normed",
                                             "Mathlib.LinearAlgebra.Matrix"),
}
GAPS = {
    "compilers": "Lean compiler internals and semantics proxies. A verified compiler development needs a separate admission.",
    "computer security": "Cryptographic foundations and protocols are represented. System security lacks direct native coverage here.",
    "networks": "Distributed protocol models provide neighboring material. Dedicated networking semantics need another source.",
    "databases": "No direct database-theory module family selected.",
    "operating systems": "No direct operating-systems module family selected.",
    "automated reasoning, SAT, and SMT": "The selected Lean-SMT profile covers native reconstruction and translation. Solver runs require separate evidence.",
    "set theory": "The Metamath.Set module spans mathematics and logic, and therefore overlaps multiple rows.",
}


def compare(corpus):
    root = generation_path(corpus).resolve()
    manifest = read(root / "manifest.json")
    inventories = {row["source"]: read(root / row["module_inventory"]["path"])
                   for row in manifest["sources"]}
    with closing(sqlite3.connect((root / manifest["catalog"]["path"]).as_uri() + "?mode=ro", uri=True)) as db:
        reviewed = db.execute("""
            SELECT d.source,d.module,a.concept FROM alignments a JOIN declarations d
            ON (a.source,a.revision,a.name)=(d.source,d.revision,d.name) WHERE a.state='reviewed'
        """).fetchall()
    graph = Graph().parse(CANONICAL)
    canonical_links = set()
    for file in (ROOT / "domains").glob("*/links/lean-formal-knowledge.ttl"):
        canonical_links.update(Graph().parse(file))
    result = {}
    for area, prefixes in TOPICS.items():
        def includes(module):
            return any(module == prefix or module.startswith(prefix + ".") for prefix in prefixes)

        concepts = {concept for source, mod, concept in reviewed if includes(mod)}
        anchors = {C[concept] for concept in concepts}
        evidence = {}
        for source, modules in sorted(inventories.items()):
            matching = {name: row for name, row in modules.items() if includes(name)}
            if not matching:
                continue
            counts = Counter(r["status"] for r in matching.values())
            evidence[source] = {
                "module_states": dict(counts),
                "imported_declarations": sum(row.get("imported", 0) for row in matching.values()),
                "module_examples": list(sorted(matching))[:4],
            }
        result[area] = {
            "module_prefixes": prefixes, "native_sources": evidence,
            "canonically_aligned_concepts": sorted(concepts),
            "added_scientific_links": sorted([str(s).removeprefix(str(C)), str(p).removeprefix(str(V)),
                                               str(o).removeprefix(str(C))]
                                              for s, p, o in canonical_links
                                              if (s in anchors or o in anchors) and (s, p, o) in graph),
            "coverage_gap": GAPS.get(area),
        }
    return {"profile": "lean-disciplinary-observations/v1",
            "corpus_manifest_sha256": checksum(root / "manifest.json"),
            "method": "Module-prefix proxies overlap. Counts measure compiled observations and editorial links.",
            "areas": result}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus", type=Path)
    args = parser.parse_args()
    print(json.dumps(compare(args.corpus), indent=2, sort_keys=True, ensure_ascii=False))


if __name__ == "__main__":
    main()

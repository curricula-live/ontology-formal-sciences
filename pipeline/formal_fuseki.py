"""Rehearse formal-corpus navigation with selected partitions in local Fuseki/TDB2."""
import argparse
import gzip
import json
import shutil
from pathlib import Path
import socket
import tempfile
from time import monotonic
from urllib.request import Request, urlopen

from pipeline.common import BASE, ROOT, checksum, read, write
from pipeline.formal_partitions import generation_path
from pipeline.fuseki_rehearsal import query, start, stop
from pipeline.package_check import verify

PREFIXES = f"""
PREFIX c: <{BASE}concept/>
PREFIX g: <{BASE}graph/>
PREFIX v: <{BASE}vocab/>
PREFIX dct: <http://purl.org/dc/terms/>
PREFIX prov: <http://www.w3.org/ns/prov#>
"""
QUESTIONS = {
    "concept_to_formalization": """
        SELECT ?definition ?statement WHERE {
          GRAPH g:formal-alignments { c:omega-regular-language v:hasFormalPropertyWitness ?definition }
          GRAPH g:formal-asserted { ?definition v:formalStatementText ?statement }
        }""",
    "declaration_to_concept": """
        SELECT DISTINCT ?concept WHERE {
          GRAPH g:formal-asserted {
            ?stable dct:identifier "Language.IsRegular.iff_finite_syntacticMonoid" ;
                    v:hasFormalRevision ?declaration
          }
          GRAPH g:formal-alignments { ?concept v:hasFormalCorrectnessResult ?declaration }
        } ORDER BY ?concept""",
    "relevant_theorems": """
        SELECT ?result ?theorem WHERE {
          GRAPH g:asserted { ?result v:requiresPremise c:omega-regular-language }
          GRAPH g:formal-alignments { ?result v:hasFormalCorrectnessResult ?theorem }
          GRAPH g:formal-asserted { ?theorem v:formalDeclarationKind "theorem" }
        } ORDER BY ?result""",
    "algorithm_and_correctness": """
        SELECT ?specification ?implementation ?proof WHERE {
          GRAPH g:formal-alignments {
            c:comparison-sort-correctness v:hasFormalization ?specification .
            c:opencs-c32507 v:hasFormalImplementation ?implementation ;
                           v:hasFormalCorrectnessResult ?proof
          }
          GRAPH g:formal-asserted {
            ?specification v:formalStatementText ?type .
            ?stable dct:identifier "Cslib.Algorithms.Lean.TimeM.mergeSort" ;
                    v:hasFormalRevision ?implementation .
            ?proof v:formalDeclarationKind "theorem" ; v:formalStatementText ?statement
          }
          FILTER(CONTAINS(?statement, "TimeM.mergeSort"))
        }""",
    "alternative_formalization": """
        SELECT ?alternative WHERE {
          GRAPH g:formal-alignments {
            c:two-way-nondeterministic-automaton v:hasAlternativeFormalization ?alternative
          }
          GRAPH g:formal-asserted { ?alternative v:formalStatementText ?statement }
        }""",
    "source_and_revision": """
        SELECT ?source ?revision ?url WHERE {
          GRAPH g:formal-alignments { c:causal-consistency v:hasFormalization ?definition }
          GRAPH g:formal-asserted { ?definition v:formalDeclaredIn ?module }
          GRAPH g:formal-provenance {
            ?module dct:isPartOf ?sourceRevision ; prov:hadPrimarySource ?url .
            ?sourceRevision dct:identifier ?source ; dct:hasVersion ?revision
          }
        }""",
    "proof_dependencies": """
        SELECT DISTINCT ?predicate ?dependency WHERE {
          GRAPH g:formal-alignments {
            c:buchi-intersection-construction v:hasFormalCorrectnessResult ?proof
          }
          GRAPH g:formal-asserted {
            VALUES ?predicate { v:formalProofDependsOn v:formalTypeDependsOn v:formalUsesAxiom }
            ?proof ?predicate ?dependency
          }
        } ORDER BY ?predicate ?dependency LIMIT 20""",
}
MINIMUM_ROWS = {"declaration_to_concept": 2, "relevant_theorems": 3}
PILOT_QUESTIONS = {
    "proof_reconstruction_witness": """
        SELECT ?theorem ?statement WHERE {
          GRAPH g:formal-alignments {
            c:list-clause-resolution-soundness v:hasFormalCorrectnessResult ?theorem .
            c:propositional-resolution-soundness v:hasFormalCorrectnessResult ?theorem
          }
          GRAPH g:formal-asserted { ?theorem v:formalStatementText ?statement }
        }""",
    "turing_translation_correctness": """
        SELECT ?compiler ?theorem WHERE {
          GRAPH g:formal-alignments {
            c:turing-program-to-post-turing-translation v:hasFormalization ?compiler ;
                                                       v:hasFormalCorrectnessResult ?theorem
          }
          GRAPH g:formal-asserted {
            ?compiler v:formalStatementText ?signature .
            ?theorem v:formalDeclarationKind "theorem"
          }
        }""",
}


def load_file(server, path):
    size = path.stat().st_size
    started = monotonic()
    with path.open("rb") as stream:
        request = Request(server + "/release", data=stream, method="POST",
                          headers={"Content-Type": "application/n-quads", "Content-Length": str(size)})
        with urlopen(request, timeout=180) as response:
            response.read()
    return {"bytes": size, "seconds": round(monotonic() - started, 3)}


def rehearse(jar, corpus, package):
    verify(package)
    root = generation_path(corpus)
    manifest = read(root / "manifest.json")
    paths = [manifest["navigation"]["rdf"]]
    paths.extend(p["rdf"] for s in manifest["sources"] if s["source"] == "cslib"
                 for p in s["partitions"] if any(f"-Cslib.{family}." in p["rdf"]["path"]
                                                for family in ("Computability", "Algorithms")))
    if len(paths) == 1:
        raise ValueError("Missing CSLib computability partitions")
    selected_pilot = any(s["source"] == "lean-smt" for s in manifest["sources"])
    questions = QUESTIONS
    if selected_pilot:
        paths.extend(p["rdf"] for s in manifest["sources"] for p in s["partitions"]
                     if s["source"] == "lean-smt" or
                     s["source"] == "mathlib4" and "-Mathlib.Computability." in p["rdf"]["path"])
        questions = QUESTIONS | PILOT_QUESTIONS
    with tempfile.TemporaryDirectory(prefix="formal-tdb2-") as temp:
        directory = Path(temp)
        (directory / "tdb2").mkdir()
        with socket.socket() as reserve:
            reserve.bind(("127.0.0.1", 0))
            port = reserve.getsockname()[1]
        log_path = directory / "fuseki.log"
        process = None
        try:
            with log_path.open("wb") as log:
                process, server = start(port, jar.resolve(), directory, log)
                loads = [dict(path="formal-sciences.nq", **load_file(server, package / "formal-sciences.nq"))]
                for item in paths:
                    origin = root / item["path"]
                    if checksum(origin) != item["sha256"]:
                        raise ValueError(f"Corpus checksum changed: {origin}")
                    rdf = directory / "partition.nq"
                    with gzip.open(origin, "rb") as zipped, rdf.open("wb") as stream:
                        shutil.copyfileobj(zipped, stream)
                    loads.append(dict(path=item["path"], **load_file(server, rdf)))
                    rdf.unlink()
                started = monotonic()
                counts = query(server, "SELECT ?g (COUNT(*) AS ?size) WHERE { GRAPH ?g { ?s ?p ?o } } GROUP BY ?g")
                counts = {r["g"]["value"]: int(r["size"]["value"]) for r in counts["results"]["bindings"]}
                count_seconds = round(monotonic() - started, 3)
                results = {}
                for label, sparql in questions.items():
                    started = monotonic()
                    rows = query(server, PREFIXES + sparql)["results"]["bindings"]
                    if len(rows) < MINIMUM_ROWS.get(label, 1):
                        raise ValueError(f"Insufficient query results for {label}")
                    results[label] = {"rows": len(rows), "seconds": round(monotonic() - started, 3)}
                stop(process)
                process, server = start(port, jar.resolve(), directory, log)
                if len(query(server, PREFIXES + QUESTIONS["relevant_theorems"])["results"]["bindings"]) != results[
                    "relevant_theorems"]["rows"]:
                    raise ValueError("TDB2 query output changed across restart")
        except Exception as exc:
            tail = "\n".join(log_path.read_text(errors="replace").splitlines()[-12:])
            raise RuntimeError(f"{exc}\n{tail}") from exc
        finally:
            if process is not None:
                stop(process)
    return {"generation": root.name, "canonical_manifest_sha256": checksum(package / "manifest.json"),
            "engine_jar_sha256": checksum(jar), "loads": loads, "named_graph_counts": counts,
            "count_seconds": count_seconds, "queries": results, "tdb2_reopened": True}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("jar", type=Path)
    parser.add_argument("corpus", type=Path)
    parser.add_argument("--package", type=Path, default=ROOT / "dist")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = rehearse(args.jar, args.corpus, args.package)
    write(args.output, report)
    print(json.dumps(report, indent=2))

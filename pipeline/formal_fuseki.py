"""Rehearse formal-corpus navigation with selected partitions in local Fuseki/TDB2."""
import argparse
import gzip
import json
import shutil
from pathlib import Path
import socket
from statistics import median, quantiles
import tempfile
from time import monotonic
from urllib.request import Request, urlopen

from pipeline.common import BASE, ROOT, checksum, read, write
from pipeline.formal_partitions import generation_path
from pipeline.formal_select import select
from pipeline.fuseki_rehearsal import query, start, stop
from pipeline.package_check import verify

PREFIXES = f"""
PREFIX c: <{BASE}concept/>
PREFIX g: <{BASE}graph/>
PREFIX v: <{BASE}vocab/>
PREFIX dct: <http://purl.org/dc/terms/>
PREFIX prov: <http://www.w3.org/ns/prov#>
PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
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
MINIMUM_ROWS = {"declaration_to_concept": 2, "relevant_theorems": 3, "fourier_walsh_expansion_and_parseval": 2,
                "leftover_hash_premises": 2}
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
SELECTED_QUESTIONS = {
    "cross_foundation_product": """
        SELECT DISTINCT ?system ?revision ?declaration WHERE {
          GRAPH g:formal-alignments {
            c:cartesian-product v:hasAlternativeFormalization ?declaration
          }
          GRAPH g:formal-asserted {
            ?declaration v:formalDeclaredIn ?module ; v:formalStatementText ?statement
          }
          GRAPH g:formal-provenance {
            ?module dct:isPartOf ?source .
            ?source dct:hasVersion ?revision ; v:formalProofSystem ?system
          }
        } ORDER BY ?system""",
    "metamath_proof_scope": """
        SELECT DISTINCT ?concept ?axiom WHERE {
          GRAPH g:formal-alignments { ?concept v:hasFormalCorrectnessResult ?proof }
          GRAPH g:formal-asserted {
            ?stable dct:identifier "syl" ; v:hasFormalRevision ?proof .
            ?proof v:formalStatementText ?statement ;
                   v:formalVerificationStatus "metamath-proof-verified" ; v:formalUsesAxiom ?axiom
          }
          FILTER(CONTAINS(?statement,"Hypothesis syl.1") && CONTAINS(?statement,"Hypothesis syl.2"))
        } ORDER BY ?axiom""",
    "hash_map_operation_and_property": """
        SELECT ?implementation ?statement WHERE {
          GRAPH g:formal-alignments {
            c:hash-map-insertion v:hasFormalImplementation ?implementation .
            c:hash-table-key-value-map v:hasFormalPropertyWitness ?law
          }
          GRAPH g:formal-asserted {
            ?implementation v:formalDeclarationKind "definition" .
            ?law v:formalStatementText ?statement
          }
          FILTER(CONTAINS(?statement,"LawfulHashable") && CONTAINS(?statement,"EquivBEq"))
        }""",
    "smt_preprocessing_and_arithmetic": """
        SELECT ?intStatement ?ratStatement WHERE {
          GRAPH g:formal-alignments {
            c:smt-additive-strict-bound-reconstruction
              v:hasFormalPropertyWitness ?integerTheorem ; v:hasAlternativeFormalization ?ratTheorem .
            c:smt-lean-goal-normalization v:hasFormalImplementation ?routine
          }
          GRAPH g:formal-asserted {
            ?integerTheorem v:formalStatementText ?intStatement .
            ?ratTheorem v:formalStatementText ?ratStatement .
            ?routine v:formalDeclarationKind "definition"
          }
        }""",
}
POLYNOMIAL_PRESERVATION = """
    SELECT ?declaration ?statement WHERE {
      GRAPH g:formal-alignments {
        c:smt-integer-polynomial-evaluation-preservation v:hasFormalCorrectnessResult ?declaration
      }
      GRAPH g:formal-asserted {
        ?declaration v:formalDeclarationKind "theorem" ; v:formalStatementText ?statement
      }
      FILTER(CONTAINS(?statement, "toPolynomial") && CONTAINS(?statement, "denote"))
    }"""
KRUSKAL_CONNECTIVITY = """
    SELECT ?implementation ?theorem WHERE {
      GRAPH g:formal-alignments {
        c:kruskal-s-algorithm v:hasFormalImplementation ?implementation ;
                             v:hasFormalCorrectnessResult ?theorem
      }
      GRAPH g:formal-asserted {
        ?implementation v:formalDeclarationKind "definition" .
        ?theorem v:formalStatementText ?statement
      }
      FILTER(CONTAINS(?statement, "Kruskal.SpansLike"))
    }"""
SINGLETON_PROOF = """
    SELECT ?theorem ?statement WHERE {
      GRAPH g:asserted { c:singleton-bound v:requiresPremise c:code-minimum-hamming-distance }
      GRAPH g:formal-alignments { c:singleton-bound v:hasFormalCorrectnessResult ?theorem }
      GRAPH g:formal-asserted {
        ?stable dct:identifier "ErrorCorrectingCodes.Codeword.singleton_bound" ; v:hasFormalRevision ?theorem .
        ?theorem v:formalVerificationStatus "compiled-theorem-with-body" ; v:formalStatementText ?statement
      }
      FILTER(CONTAINS(?statement, "distance") && CONTAINS(?statement, "Nontrivial"))
    }"""
OPEN_COMPLEXITY_STATEMENT = """
    SELECT ?statement ?verification WHERE {
      GRAPH g:formal-alignments {
        c:p-versus-np-separation-conjecture v:hasRelatedFormalDeclaration ?declaration
      }
      GRAPH g:formal-asserted {
        ?declaration v:formalMathematicalStatus "source-reported-open" ;
                     v:formalVerificationStatus ?verification ; v:formalStatementText ?statement .
      }
      FILTER(?verification = "direct-admitted-dependency")
    }"""
BOOLEAN_FOURIER_WALSH = """
    SELECT ?result ?statement WHERE {
      VALUES ?result { c:fourier-walsh-expansion c:fourier-walsh-parseval-identity }
      GRAPH g:asserted { ?result skos:related c:fourier-walsh-coefficient }
      GRAPH g:formal-alignments { ?result v:hasFormalCorrectnessResult ?theorem }
      GRAPH g:formal-asserted {
        ?theorem v:formalVerificationStatus "compiled-theorem-with-body" ; v:formalStatementText ?statement
      }
      FILTER(CONTAINS(?statement, "BooleanAnalysis.fourierCoeff"))
    }"""
SELECTED_EXPANSION = {
    "boolean-circuit-sat-np-completeness": ("circuit_satisfiability_classification", """
        SELECT ?theorem ?statement WHERE {
          GRAPH g:formal-alignments {
            c:boolean-circuit-sat-np-completeness v:hasFormalCorrectnessResult ?theorem
          }
          GRAPH g:formal-asserted {
            ?theorem v:formalVerificationStatus "compiled-theorem-with-body" ; v:formalStatementText ?statement
          }
          FILTER(CONTAINS(?statement, "NPComplete") && CONTAINS(?statement, "dagCktSatLang"))
        }"""),
    "leftover-hash-lemma": ("leftover_hash_premises", """
        SELECT ?premise ?theorem WHERE {
          GRAPH g:asserted { c:leftover-hash-lemma v:requiresPremise ?premise }
          GRAPH g:formal-alignments { c:leftover-hash-lemma v:hasFormalCorrectnessResult ?theorem }
          GRAPH g:formal-asserted {
            ?theorem v:formalVerificationStatus "compiled-theorem-with-body" ; v:formalStatementText ?statement
          }
          FILTER(CONTAINS(?statement, "IsUniversal") && CONTAINS(?statement, "HasMinEntropy"))
        } ORDER BY ?premise"""),
    "boolean-cube-kkl-influence-bound": ("kkl_influence_bound", """
        SELECT ?theorem ?statement WHERE {
          GRAPH g:formal-alignments { c:boolean-cube-kkl-influence-bound v:hasFormalCorrectnessResult ?theorem }
          GRAPH g:formal-asserted {
            ?theorem v:formalVerificationStatus "compiled-theorem-with-body" ; v:formalStatementText ?statement
          }
          FILTER(CONTAINS(?statement, "cubeVariance") && CONTAINS(?statement, "influence"))
        }"""),
    "square-root-sum-polynomial-time-question": ("open_square_root_sum", """
        SELECT ?theorem ?statement WHERE {
          GRAPH g:formal-alignments { c:square-root-sum-polynomial-time-question v:hasRelatedFormalDeclaration ?theorem }
          GRAPH g:formal-asserted {
            ?theorem v:formalMathematicalStatus "source-reported-open" ;
                     v:formalVerificationStatus "direct-admitted-dependency" ; v:formalStatementText ?statement
          }
          FILTER(CONTAINS(?statement, "IsPolyTime") && CONTAINS(?statement, "squareRootSum"))
        }"""),
    "many-one-reduction": ("cross_foundation_many_one_reduction", """
        SELECT DISTINCT ?system ?statement WHERE {
          GRAPH g:formal-alignments { c:many-one-reduction v:hasAlternativeFormalization ?declaration }
          GRAPH g:formal-asserted { ?declaration v:formalDeclaredIn ?module ; v:formalStatementText ?statement }
          GRAPH g:formal-provenance { ?module dct:isPartOf/v:formalProofSystem ?system }
        } ORDER BY ?system"""),
}


def load_file(server, path):
    size = path.stat().st_size
    started = monotonic()
    with path.open("rb") as stream:
        request = Request(server + "/release", data=stream, method="POST",
                          headers={"Content-Type": "application/n-quads", "Content-Length": str(size)})
        with urlopen(request, timeout=900) as response:
            response.read()
    return {"bytes": size, "seconds": round(monotonic() - started, 3)}


def rehearse(jar, corpus, package, concepts=(), repetitions=1):
    verify(package)
    root = generation_path(corpus)
    manifest = read(root / "manifest.json")
    paths = [manifest["navigation"]["rdf"]]
    paths.extend(p["rdf"] for s in manifest["sources"] if s["source"] == "cslib"
                 for p in s["partitions"] if any(f"-Cslib.{family}." in p["rdf"]["path"]
                                                for family in ("Computability", "Algorithms")))
    if len(paths) == 1 and not concepts:
        raise ValueError("Missing CSLib computability partitions")
    selected_pilot = any(s["source"] == "lean-smt" for s in manifest["sources"])
    questions = QUESTIONS
    if selected_pilot:
        paths.extend(p["rdf"] for s in manifest["sources"] for p in s["partitions"]
                     if s["source"] == "lean-smt" or
                     s["source"] == "mathlib4" and "-Mathlib.Computability." in p["rdf"]["path"])
        questions = QUESTIONS | PILOT_QUESTIONS
    if concepts:
        paths = select(corpus, concepts)["shards"]
        questions = SELECTED_QUESTIONS
        if "smt-integer-polynomial-evaluation-preservation" in concepts:
            questions = questions | {"smt_polynomial_preservation": POLYNOMIAL_PRESERVATION}
        if "causal-consistency" in concepts:
            questions = questions | {"source_and_revision": QUESTIONS["source_and_revision"]}
        if "kruskal-s-algorithm" in concepts:
            questions = questions | {"kruskal_connectivity_and_weight": KRUSKAL_CONNECTIVITY}
        if "singleton-bound" in concepts:
            questions = questions | {"singleton_bound_with_distance_premise": SINGLETON_PROOF}
        if "p-versus-np-separation-conjecture" in concepts:
            questions = questions | {"complexity_conjecture_and_admission": OPEN_COMPLEXITY_STATEMENT}
        if {"fourier-walsh-expansion", "fourier-walsh-parseval-identity"} <= set(concepts):
            questions = questions | {"fourier_walsh_expansion_and_parseval": BOOLEAN_FOURIER_WALSH}
        questions = questions | dict(SELECTED_EXPANSION[item] for item in concepts if item in SELECTED_EXPANSION)
        # Load Metamath after measuring the prepared Lean answers.
        paths.sort(key=lambda item: ("metamath-set-mm/" in item["path"], item["path"]))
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
                before = None
                for item in paths:
                    if concepts and before is None and item["path"].startswith("metamath-set-mm/"):
                        before = query(server, PREFIXES + SELECTED_QUESTIONS["cross_foundation_product"])[
                            "results"]["bindings"]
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
                results, answers = {}, {}
                for label, sparql in questions.items():
                    started = monotonic()
                    rows = query(server, PREFIXES + sparql)["results"]["bindings"]
                    if len(rows) < MINIMUM_ROWS.get(label, 1):
                        raise ValueError(f"Insufficient query results for {label}")
                    results[label] = {"rows": len(rows), "seconds": round(monotonic() - started, 3)}
                    answers[label] = sorted(json.dumps(row, sort_keys=True) for row in rows)
                    if label == "cross_foundation_product":
                        systems = {row["system"]["value"] for row in rows}
                        if systems != {"Lean 4", "Metamath"} or not before or {
                                row["system"]["value"] for row in before} != {"Lean 4"}:
                            raise ValueError("Cross-foundation data did not extend the existing Lean answer")
                        results[label]["before_rows"] = len(before)
                        results[label]["systems"] = sorted(systems)
                    if label == "cross_foundation_many_one_reduction":
                        systems = {row["system"]["value"] for row in rows}
                        if systems != {"Lean 4", "Rocq"}:
                            raise ValueError("Missing Lean or Rocq many-one reduction scope")
                        results[label]["systems"] = sorted(systems)
                if repetitions > 1:
                    timings = {label: [] for label in questions}
                    for _ in range(repetitions):
                        for label, sparql in questions.items():
                            started = monotonic()
                            rows = query(server, PREFIXES + sparql)["results"]["bindings"]
                            timings[label].append(monotonic() - started)
                            if sorted(json.dumps(row, sort_keys=True) for row in rows) != answers[label]:
                                raise ValueError(f"Repeated query changed its answers: {label}")
                    for label, elapsed in timings.items():
                        results[label].update(warm_samples=len(elapsed), warm_median_ms=round(median(elapsed) * 1000, 3),
                                              warm_p95_ms=round(quantiles(elapsed, n=20, method="inclusive")[-1] * 1000, 3))
                proc_status = Path(f"/proc/{process.pid}/status")
                peak_rss = next((int(line.split()[1]) for line in proc_status.read_text().splitlines()
                                 if line.startswith("VmHWM:")), None) if proc_status.is_file() else None
                stop(process)
                tdb2_bytes = sum(f.stat().st_size for f in (directory / "tdb2").rglob("*") if f.is_file())
                started = monotonic()
                process, server = start(port, jar.resolve(), directory, log)
                restart_seconds = round(monotonic() - started, 3)
                for label, sparql in questions.items():
                    rows = query(server, PREFIXES + sparql)["results"]["bindings"]
                    if sorted(json.dumps(row, sort_keys=True) for row in rows) != answers[label]:
                        raise ValueError(f"TDB2 query output changed across restart: {label}")
        except Exception as exc:
            tail = "\n".join(log_path.read_text(errors="replace").splitlines()[-12:])
            raise RuntimeError(f"{exc}\n{tail}") from exc
        finally:
            if process is not None:
                stop(process)
    return {"generation": root.name, "canonical_manifest_sha256": checksum(package / "manifest.json"),
            "engine_jar_sha256": checksum(jar), "loads": loads, "named_graph_counts": counts,
            "count_seconds": count_seconds, "queries": results, "tdb2_reopened": True,
            "tdb2_bytes": tdb2_bytes, "peak_java_rss_kib": peak_rss, "restart_seconds": restart_seconds}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("jar", type=Path)
    parser.add_argument("corpus", type=Path)
    parser.add_argument("--package", type=Path, default=ROOT / "dist")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--concept", action="append", default=[], help="Run the selected cross-system profile")
    parser.add_argument("--repetitions", type=int, default=1, help="Recheck each answer and measure warm requests")
    args = parser.parse_args()
    if args.repetitions < 1:
        parser.error("The repetition count must be positive")
    report = rehearse(args.jar, args.corpus, args.package, args.concept, args.repetitions)
    write(args.output, report)
    print(json.dumps(report, indent=2))

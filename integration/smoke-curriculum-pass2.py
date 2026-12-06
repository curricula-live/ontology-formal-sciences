"""Install a Pass 2 bundle and exercise the Java API on loopback."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import socket
import subprocess
import tempfile
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import urlopen


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_text())


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def request(base, path, status=200, **query):
    url = f"{base}{path}" + (f"?{urlencode(query)}" if query else "")
    try:
        with urlopen(url, timeout=15) as result:
            require(result.status == status, f"{url}: unexpected HTTP {result.status}")
            return json.load(result)
    except HTTPError as exc:
        body = exc.read()
        require(exc.code == status, f"{url}: unexpected HTTP {exc.code}: {body.decode()}")
        return json.loads(body)


def http_case(java, env, log, check):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    with log.open("w") as stream:
        process = subprocess.Popen(
            [*java, "--server.address=127.0.0.1", f"--server.port={port}"],
            env=env, stdout=stream, stderr=subprocess.STDOUT,
        )
        try:
            base = f"http://127.0.0.1:{port}/api/v1"
            for _ in range(90):
                require(process.poll() is None, f"API exited; see {log}")
                try:
                    request(base, "/knowledge/publication")
                    break
                except (URLError, TimeoutError):
                    time.sleep(1)
            else:
                raise RuntimeError(f"API startup timed out; see {log}")
            check(base)
        finally:
            process.terminate()
            try:
                process.wait(timeout=15)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


def smoke(java, bundle, rc6, logs, *, extra_checks=None, additional_placements=()):
    logs.mkdir(parents=True, exist_ok=True)
    receipt_path = bundle / "receipt.json"
    receipt = read(receipt_path)
    canonical = receipt["canonical_manifest_sha256"]
    projection = receipt["projection_manifest_sha256"]
    clean = {key: value for key, value in os.environ.items()
             if not key.startswith(("CURRICULA_RDF_", "CURRICULA_FORMAL_"))}
    with tempfile.TemporaryDirectory(prefix="curricula-pass2-staging-") as root:
        good = clean | {"CURRICULA_RDF_STORE": str(Path(root) / "managed")}
        installer = subprocess.run([*java, "knowledge-activate", str(bundle), digest(receipt_path)],
                                   env=good, capture_output=True, text=True)
        (logs / "activation.log").write_text(installer.stdout + installer.stderr)
        installer.check_returncode()

        def matched(base):
            actual = request(base, "/knowledge/publication")
            require(actual["manifestSha256"] == canonical, "Canonical manifest differs")
            formal = request(base, "/knowledge/formal/publication")
            require(formal["availability"] == "AVAILABLE" and formal["managed"]
                    and formal["publication"]["projectionManifestSha256"] == projection
                    and formal["activeCanonicalManifestSha256"] == canonical
                    and formal["receipt"] == digest(receipt_path), "Formal layer missing or misbound")
            for slug in ("dpll-algorithm", "binary-search", "bayes-theorem", "operating-systems",
                         "program-variable", "program-assignment", "programming-data-type", "binary-numeral",
                         "control-flow-sequence", "control-flow-selection", "control-flow-iteration",
                         "array-data-structure", "spreadsheet"):
                row = request(base, "/concepts/by-iri", iri=f"https://curricula.live/id/formal-sciences/concept/{slug}")
                require(row["slug"] == slug, f"Concept lookup failed: {slug}")
            sources = read(Path(__file__).resolve().parents[1] /
                           "reviews/approved/preuniversity-curriculum-pass2.json")["sources"]
            placements = {}
            for source, entry in sources.items():
                for section, details in entry["sections"].items():
                    target = f"https://curricula.live/id/formal-sciences/curriculum/{source}/{section}"
                    page = details.get("publication_page", details["pdf_page"])
                    for concept in details["concepts"]:
                        placements.setdefault(concept, set()).add((target, f'{entry["url"]}#page={page}'))
            for concept, source, section in additional_placements:
                entry = sources[source]
                metadata = entry["sections"][section]
                page = metadata.get("publication_page", metadata["pdf_page"])
                target = f"https://curricula.live/id/formal-sciences/curriculum/{source}/{section}"
                placements.setdefault(concept, set()).add((target, f'{entry["url"]}#page={page}'))
            for concept, expected in placements.items():
                rows = request(base, f"/concepts/{concept}/provenance",
                               predicate="https://curricula.live/ns/education#curriculumMapping")
                actual = {(row["object"], row["source"]) for row in rows
                          if row["identifier"] and "PDF p." in row["identifier"]}
                require(actual == expected, f"Curriculum placements differ for {concept}")
            baseline = request(base, "/concepts/dpll-algorithm/relationships", graph="asserted")
            require(any(row["object"].endswith("/boolean-satisfiability") for row in baseline),
                    "Baseline SAT relationship missing")
            links = request(base, "/concepts/ontomath-pro-e2114/relationships", graph="asserted",
                            predicate="http://www.w3.org/2004/02/skos/core#broader")
            require(any(row["object"].endswith("/mathematics") for row in links)
                    and all(not row["object"].endswith("/number-theory") for row in links),
                    "The revised Number hierarchy was not served")
            formal_cases = {}
            for slug in ("kruskal-s-algorithm", "many-one-reduction", "cartesian-product"):
                evidence = request(base, "/knowledge/formal/evidence", concept=slug, limit=10)["result"]
                require(evidence["availability"] == "AVAILABLE" and evidence["items"], f"No formal evidence: {slug}")
                item = evidence["items"][0]
                revision = item["alignment"]["revisionId"]
                decl = request(base, "/knowledge/formal/declaration", revision=revision)["result"]
                require(decl["availability"] == "AVAILABLE", f"No declaration: {revision}")
                deps = request(base, "/knowledge/formal/dependencies", revision=revision, limit=10)["result"]
                require(deps["availability"] == "AVAILABLE", f"No dependencies response: {revision}")
                formal_cases[slug] = {"revision": revision, "dependency_count": deps["total"]}
            require(any(case["dependency_count"] > 0 for case in formal_cases.values()),
                    "Representative declarations have no served dependency observations")
            additional = {} if extra_checks is None else extra_checks(base)
            return {"canonical": canonical, "projection": projection, "receipt": digest(receipt_path),
                    "baseline_topics": 4, "pass1_topics": 9, "placement_sources_checked": len(sources),
                    "placements_checked": sum(map(len, placements.values())),
                    "number_hierarchy": "PASS", "formal_queries": formal_cases} | additional

        result = {}
        http_case(java, good, logs / "api-matched.log", lambda base: result.update(matched(base)))

        old = read(rc6 / "manifest.json")
        mismatched = clean | {
            "CURRICULA_RDF_STORE": str(Path(root) / "legacy"),
            "CURRICULA_RDF_PACKAGE_DIR": str(bundle / "canonical"),
            "CURRICULA_RDF_MANIFEST_SHA256": canonical,
            "CURRICULA_RDF_COMMIT": receipt["canonical_commit"],
            "CURRICULA_FORMAL_PROJECTION_DIR": str(rc6),
            "CURRICULA_FORMAL_PROJECTION_SHA256": digest(rc6 / "manifest.json"),
            "CURRICULA_FORMAL_CANONICAL_SHA256": old["canonical_manifest_sha256"],
            "CURRICULA_FORMAL_CORPUS_GENERATION": old["corpus_generation"],
        }

        def rejected(base):
            require(request(base, "/knowledge/publication")["manifestSha256"] == canonical,
                    "Canonical package unavailable after stale projection")
            formal = request(base, "/knowledge/formal/evidence", 409, concept="kruskal-s-algorithm")["result"]
            require(formal["availability"] == "INCOMPATIBLE_PUBLICATION", "Stale projection was accepted")
            result["rc6_mismatch"] = {"http": 409, "availability": formal["availability"]}

        http_case(java, mismatched, logs / "api-mismatch.log", rejected)
    (logs / "java-staging.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("java", type=Path)
    parser.add_argument("jar", type=Path)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("rc6", type=Path)
    parser.add_argument("logs", type=Path)
    args = parser.parse_args()
    smoke([str(args.java), "-jar", str(args.jar)], args.bundle.resolve(), args.rc6.resolve(), args.logs)

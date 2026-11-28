"""Normalize native Lean extraction records into a complementary RDF corpus.

The formal corpus is intentionally separate from the six-file canonical release:
formal declarations are evidence-bearing source records, not SKOS concepts.
"""
from __future__ import annotations

import argparse
from collections import Counter
import gzip
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
from urllib.parse import quote

from rdflib import Dataset, Literal, RDF, RDFS, URIRef
from rdflib.namespace import DCTERMS, PROV
from rdflib.plugins.serializers.nt import _quoteLiteral

from pipeline.common import BASE, C, ROOT, V, checksum, read, write

FORMAL = BASE + "formal/"
ASSERTED_GRAPH = URIRef(BASE + "graph/formal-asserted")
ALIGNMENT_GRAPH = URIRef(BASE + "graph/formal-alignments")
PROVENANCE_GRAPH = URIRef(BASE + "graph/formal-provenance")
PILOT = ROOT / "formal" / "pilot"
SOURCES = ROOT / "formal" / "sources.json"
ALIGNMENTS = PILOT / "alignments.json"

REQUIRED_FIELDS = {
    "record_type", "source", "revision", "name", "kind", "module",
    "universe_parameters", "elaborated_type", "body", "body_available",
    "type_dependencies", "value_dependencies", "transitive_axioms",
    "related_declarations", "structure_fields", "structure_parents",
    "is_structure", "is_type_class", "is_unsafe", "is_partial",
    "is_generated_or_internal", "documentation", "source_range",
}


def digest_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def source_for_module(module: str, fallback: str) -> str:
    if module == "Init" or module.startswith("Init."):
        return "lean-core"
    if module == "Std" or module.startswith("Std."):
        return "lean-std"
    if module == "Mathlib" or module.startswith("Mathlib."):
        return "mathlib4-cslib"
    if module == "Cslib" or module.startswith("Cslib."):
        return "cslib"
    if module == "Batteries" or module.startswith("Batteries."):
        return "batteries"
    return fallback


def declaration_id(source: str, name: str) -> str:
    return f"{FORMAL}{quote(source, safe='')}/declaration/{quote(name, safe='')}"


def revision_id(source: str, revision: str, name: str) -> str:
    return (f"{FORMAL}{quote(source, safe='')}/revision/{quote(revision, safe='')}"
            f"/declaration/{quote(name, safe='')}")


def module_id(source: str, module: str) -> str:
    return f"{FORMAL}{quote(source, safe='')}/module/{quote(module, safe='')}"


def external_id(name: str) -> str:
    return f"{FORMAL}lean-name/{quote(name, safe='')}"


def _strings(row: dict, field: str) -> list[str]:
    values = row[field]
    if not isinstance(values, list) or any(not isinstance(v, str) or not v for v in values):
        raise ValueError(f"Invalid {field} on {row.get('name')}")
    if values != sorted(set(values)):
        raise ValueError(f"Non-deterministic or duplicate {field} on {row.get('name')}")
    return values


def read_extraction(path: Path) -> tuple[list[dict], dict]:
    declarations, summaries = [], []
    with path.open(encoding="utf-8") as stream:
        for number, line in enumerate(stream, 1):
            try:
                row = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid extractor JSON on line {number}") from exc
            if row.get("record_type") == "formal_declaration":
                declarations.append(row)
            elif row.get("record_type") == "extraction_summary":
                summaries.append(row)
            else:
                raise ValueError(f"Unknown extractor record on line {number}")
    if len(summaries) != 1:
        raise ValueError("Extraction must contain exactly one accounting summary")
    summary = summaries[0]
    if (summary.get("discovered") != len(declarations)
            or summary.get("discovered") != summary.get("imported", 0)
            + summary.get("excluded", 0) + summary.get("failed", 0)):
        raise ValueError("Extraction inventory does not reconcile")
    names = [row.get("name") for row in declarations]
    if len(names) != len(set(names)) or any(not isinstance(name, str) or not name for name in names):
        raise ValueError("Duplicate or invalid declaration identity")
    return declarations, summary


def normalize(declarations: list[dict], source_registry: dict) -> list[dict]:
    records = []
    for original in declarations:
        missing = REQUIRED_FIELDS - original.keys()
        if missing:
            raise ValueError(f"Missing extractor fields on {original.get('name')}: {sorted(missing)}")
        row = dict(original)
        source = source_for_module(row["module"], row["source"])
        if source not in source_registry:
            raise ValueError(f"Unregistered formal source owner: {source}")
        expected_revision = source_registry[source]["revision"]
        if row["revision"] != expected_revision:
            raise ValueError(f"Revision mismatch for {source}: {row['revision']}")
        for field in (
            "universe_parameters", "type_dependencies", "value_dependencies",
            "transitive_axioms", "related_declarations", "structure_fields",
            "structure_parents",
        ):
            _strings(row, field)
        if not isinstance(row["elaborated_type"], str) or not row["elaborated_type"]:
            raise ValueError(f"Missing elaborated type for {row['name']}")
        if row["body_available"] != (row["body"] is not None):
            raise ValueError(f"Inconsistent body availability for {row['name']}")
        body = row.pop("body")
        row["body_fingerprint"] = digest_text(body) if body is not None else None
        row["statement_fingerprint"] = digest_text(row["elaborated_type"])
        row["source"] = source
        row["stable_id"] = declaration_id(source, row["name"])
        row["revision_id"] = revision_id(source, row["revision"], row["name"])
        row["verification_status"] = (
            "admitted" if "sorryAx" in row["transitive_axioms"] else
            "kernel-checked" if row["kind"] == "theorem" and row["body_available"] else
            "not-applicable" if row["kind"] != "theorem" else "unknown"
        )
        row["mathematical_status"] = "unknown"
        records.append(row)
    records.sort(key=lambda row: (row["source"], row["name"]))
    ids = [row["stable_id"] for row in records]
    revision_ids = [row["revision_id"] for row in records]
    if len(ids) != len(set(ids)) or len(revision_ids) != len(set(revision_ids)):
        raise ValueError("Formal identity collision")
    return records


def _term(value) -> str:
    return _quoteLiteral(value) if isinstance(value, Literal) else value.n3()


def _quad(subject, predicate, obj, graph) -> str:
    return f"{_term(subject)} {_term(predicate)} {_term(obj)} {_term(graph)} ."


def rdf_lines(records: list[dict], source_registry: dict, alignments: list[dict]) -> tuple[list[str], dict]:
    quads: set[str] = set()
    by_name = {row["name"]: row for row in records}
    external = set()
    internal_dependencies = 0
    dependency_predicates = {
        "type_dependencies": V.formalTypeDependsOn,
        "transitive_axioms": V.formalUsesAxiom,
        "related_declarations": V.formalAssociatedDeclaration,
        "structure_fields": V.formalStructureField,
        "structure_parents": V.formalStructureParent,
    }

    def add(s, p, o, graph=ASSERTED_GRAPH):
        quads.add(_quad(s, p, o, graph))

    for cls, label in (
        (V.FormalDeclaration, "formal declaration"),
        (V.FormalDeclarationRevision, "formal declaration revision"),
        (V.FormalSourceRevision, "formal source revision"),
        (V.FormalSourceModule, "formal source module"),
        (V.ExternalFormalReference, "external formal reference"),
    ):
        add(cls, RDF.type, RDFS.Class)
        add(cls, RDFS.label, Literal(label, lang="en"))
    for predicate in (
        V.hasFormalRevision, V.formalDeclaredIn, V.formalDeclarationKind,
        V.formalStatementText, V.formalStatementFingerprint, V.formalBodyFingerprint,
        V.formalTypeDependsOn, V.formalDefinitionDependsOn, V.formalProofDependsOn,
        V.formalUsesAxiom, V.formalAssociatedDeclaration, V.formalStructureField,
        V.formalStructureParent, V.hasFormalization, V.candidateFormalization,
        V.formalVerificationStatus, V.formalMathematicalStatus,
    ):
        add(predicate, RDF.type, RDF.Property)

    used_sources = {row["source"] for row in records}
    for source in sorted(used_sources):
        metadata = source_registry[source]
        revision = URIRef(f"{FORMAL}{quote(source, safe='')}/revision/{metadata['revision']}")
        add(revision, RDF.type, V.FormalSourceRevision, PROVENANCE_GRAPH)
        add(revision, DCTERMS.identifier, Literal(source), PROVENANCE_GRAPH)
        add(revision, DCTERMS.hasVersion, Literal(metadata["revision"]), PROVENANCE_GRAPH)
        add(revision, DCTERMS.license, URIRef(metadata["license_url"]), PROVENANCE_GRAPH)
        add(revision, PROV.hadPrimarySource, URIRef(metadata["repository"]), PROVENANCE_GRAPH)

    modules = set()
    for row in records:
        stable, revision = URIRef(row["stable_id"]), URIRef(row["revision_id"])
        module = URIRef(module_id(row["source"], row["module"]))
        modules.add((row["source"], row["module"], module))
        add(stable, RDF.type, V.FormalDeclaration)
        add(stable, DCTERMS.identifier, Literal(row["name"]))
        add(stable, V.formalDeclaredIn, module)
        add(stable, V.hasFormalRevision, revision)
        add(revision, RDF.type, V.FormalDeclarationRevision)
        add(revision, DCTERMS.hasVersion, Literal(row["revision"]))
        add(revision, V.formalDeclarationKind, Literal(row["kind"]))
        add(revision, V.formalStatementText, Literal(row["elaborated_type"]))
        add(revision, V.formalStatementFingerprint, Literal(row["statement_fingerprint"]))
        add(revision, V.formalVerificationStatus, Literal(row["verification_status"]))
        add(revision, V.formalMathematicalStatus, Literal(row["mathematical_status"]))
        if row["body_fingerprint"]:
            add(revision, V.formalBodyFingerprint, Literal(row["body_fingerprint"]))
        if row["documentation"]:
            add(revision, DCTERMS.description, Literal(row["documentation"]))
        add(revision, PROV.wasDerivedFrom, module, PROVENANCE_GRAPH)
        value_predicate = (V.formalProofDependsOn if row["kind"] == "theorem"
                           else V.formalDefinitionDependsOn)
        families = dict(dependency_predicates)
        families["value_dependencies"] = value_predicate
        for field, predicate in families.items():
            for name in row[field]:
                target = by_name.get(name)
                if target is not None:
                    target_iri = URIRef(target["stable_id"])
                    internal_dependencies += 1
                else:
                    target_iri = URIRef(external_id(name))
                    external.add((name, target_iri))
                add(revision, predicate, target_iri)
    for source, module_name, module in sorted(modules):
        add(module, RDF.type, V.FormalSourceModule)
        add(module, DCTERMS.identifier, Literal(module_name))
        source_revision = URIRef(
            f"{FORMAL}{quote(source, safe='')}/revision/{source_registry[source]['revision']}")
        add(module, DCTERMS.isPartOf, source_revision)
    for name, iri in sorted(external):
        add(iri, RDF.type, V.ExternalFormalReference)
        add(iri, DCTERMS.identifier, Literal(name))

    states = Counter()
    for alignment in alignments:
        state = alignment.get("state")
        if state not in {"reviewed", "candidate", "rejected"}:
            raise ValueError(f"Invalid formal alignment state: {state}")
        states[state] += 1
        declaration = by_name.get(alignment.get("declaration"))
        if declaration is None:
            if state == "rejected":
                continue
            raise ValueError(f"Alignment declaration is absent: {alignment.get('declaration')}")
        concept = URIRef(str(C[alignment["concept"]]))
        declaration_iri = URIRef(declaration["stable_id"])
        predicate = V.hasFormalization if state != "candidate" else V.candidateFormalization
        if state == "reviewed":
            add(concept, predicate, declaration_iri, ALIGNMENT_GRAPH)
        elif state == "candidate":
            add(concept, predicate, declaration_iri, ALIGNMENT_GRAPH)
        evidence = URIRef(
            f"{FORMAL}alignment/{quote(alignment['id'], safe='')}")
        add(evidence, RDF.type, PROV.Entity, PROVENANCE_GRAPH)
        add(evidence, DCTERMS.identifier, Literal(alignment["id"]), PROVENANCE_GRAPH)
        add(evidence, DCTERMS.description, Literal(alignment["rationale"]), PROVENANCE_GRAPH)
        add(evidence, DCTERMS.type, Literal(state), PROVENANCE_GRAPH)
        add(evidence, RDF.subject, concept, PROVENANCE_GRAPH)
        add(evidence, RDF.predicate, predicate, PROVENANCE_GRAPH)
        add(evidence, RDF.object, declaration_iri, PROVENANCE_GRAPH)
        add(evidence, PROV.wasDerivedFrom, URIRef(declaration["revision_id"]), PROVENANCE_GRAPH)
    return sorted(quads), {
        "internal_dependency_edges": internal_dependencies,
        "external_dependency_targets": len(external),
        "alignments": dict(sorted(states.items())),
    }


def build(raw: Path, destination: Path = PILOT, alignments_path: Path = ALIGNMENTS) -> dict:
    source_registry = read(SOURCES)["sources"]
    declarations, summary = read_extraction(raw)
    records = normalize(declarations, source_registry)
    alignments = read(alignments_path)["alignments"] if alignments_path.exists() else []
    lines, graph_stats = rdf_lines(records, source_registry, alignments)
    destination.mkdir(parents=True, exist_ok=True)
    declaration_path = destination / "declarations.jsonl"
    declaration_path.write_text("".join(
        json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"
        for row in records
    ), encoding="utf-8")
    rdf_path = destination / "formal-knowledge.nq.gz"
    rdf_path.write_bytes(gzip.compress(("\n".join(lines) + "\n").encode("utf-8"), mtime=0))
    legacy_rdf = destination / "formal-knowledge.nq"
    if legacy_rdf.exists():
        legacy_rdf.unlink()
    per_source = {}
    for source in sorted({row["source"] for row in records}):
        selected = [row for row in records if row["source"] == source]
        per_source[source] = {
            "discovered": len(selected), "imported": len(selected), "excluded": 0, "failed": 0,
            "modules": len({row["module"] for row in selected}),
            "kinds": dict(sorted(Counter(row["kind"] for row in selected).items())),
            "documented": sum(row["documentation"] is not None for row in selected),
            "with_source_range": sum(row["source_range"] is not None for row in selected),
            "with_body": sum(row["body_available"] for row in selected),
        }
    manifest = {
        "contract": "curricula.formal-corpus/v1",
        "identity_policy": {
            "stable": FORMAL + "{source}/declaration/{qualified-name}",
            "revision": FORMAL + "{source}/revision/{revision}/declaration/{qualified-name}",
        },
        "input": {"extractor_summary": summary, "raw_sha256": checksum(raw)},
        "sources": per_source,
        "declarations": len(records),
        "rdf_quads": len(lines),
        "graph_statistics": graph_stats,
        "artifacts": {
            "declarations.jsonl": checksum(declaration_path),
            "formal-knowledge.nq.gz": checksum(rdf_path),
        },
    }
    write(destination / "manifest.json", manifest)
    return manifest


def check(destination: Path = PILOT) -> dict:
    manifest = read(destination / "manifest.json")
    if manifest.get("contract") != "curricula.formal-corpus/v1":
        raise ValueError("Unexpected formal corpus contract")
    for name, expected in manifest["artifacts"].items():
        if checksum(destination / name) != expected:
            raise ValueError(f"Formal corpus artifact changed: {name}")
    records = [json.loads(line) for line in (destination / "declarations.jsonl").read_text().splitlines()]
    if len(records) != manifest["declarations"]:
        raise ValueError("Formal corpus declaration count changed")
    if any(row["body_available"] and not row["body_fingerprint"] for row in records):
        raise ValueError("Available bodies require content fingerprints")
    data = gzip.decompress((destination / "formal-knowledge.nq.gz").read_bytes()).decode("utf-8")
    dataset = Dataset()
    dataset.parse(data=data, format="nquads")
    if len(dataset) != manifest["rdf_quads"]:
        raise ValueError("Formal corpus RDF quad count changed")
    return manifest


def extract_lean_pilot(lean: Path, destination: Path | None = None) -> Path:
    lean = lean.resolve(strict=True)
    version = subprocess.check_output([lean, "--version"], text=True, timeout=30)
    source_registry = read(SOURCES)["sources"]
    pin = source_registry["lean-core"]
    if pin["toolchain_version"] not in version or pin["revision"] not in version:
        raise ValueError("Lean executable differs from the formal corpus pin")
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        extractor = ROOT / "pipeline/lean/FormalExtract.lean"
        subprocess.run([lean, "-DwarningAsError=true", "-o", tmp / "FormalExtract.olean", extractor],
                       check=True, timeout=180)
        env = {**os.environ, "LEAN_PATH": str(tmp)}
        output = subprocess.check_output([lean, ROOT / "pipeline/lean/FormalPilot.lean"],
                                         env=env, text=True, timeout=300)
    path = destination or ROOT / ".cache/formal-pilot-raw.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(output, encoding="utf-8")
    return path


def main(argv=None):
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    build_parser = sub.add_parser("build")
    build_parser.add_argument("--input", required=True, type=Path)
    build_parser.add_argument("--output", type=Path, default=PILOT)
    check_parser = sub.add_parser("check")
    check_parser.add_argument("path", nargs="?", type=Path, default=PILOT)
    extract_parser = sub.add_parser("extract-lean-pilot")
    extract_parser.add_argument("--lean", required=True, type=Path)
    extract_parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    if args.command == "build":
        result = build(args.input, args.output)
    elif args.command == "check":
        result = check(args.path)
    else:
        result = {"raw": str(extract_lean_pilot(args.lean, args.output))}
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()

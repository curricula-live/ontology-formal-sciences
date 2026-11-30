"""Build sharded formal corpus artifacts from independently reconciled Lean runs."""
from __future__ import annotations

from collections import Counter, defaultdict
from contextlib import ExitStack, closing
from functools import cache
import gzip
import hashlib
import json
from pathlib import Path
import re
import shutil
import sqlite3
import tempfile
import time
from urllib.parse import quote

import pyoxigraph
from rdflib import Dataset, Graph, Literal, RDF, RDFS, SKOS, URIRef
from rdflib.namespace import DCTERMS, PROV

from pipeline.common import C, ROOT, V, checksum, read, write
from pipeline.curate import formal_semantics
from pipeline.formal import (ALIGNMENT_GRAPH, ASSERTED_GRAPH, FORMAL, PROVENANCE_GRAPH,
                             SOURCES, _quad, declaration_id, digest_text, revision_id)
from pipeline.formal_library import atomic_write

CONTRACT = "curricula.formal-corpus/v1"
PARTITION_PROFILE = "lean-module-partitions/v1"
RELATIONS = {
    "type_dependencies": V.formalTypeDependsOn,
    "transitive_axioms": V.formalUsesAxiom,
    "related_declarations": V.formalAssociatedDeclaration,
    "structure_fields": V.formalStructureField,
    "structure_parents": V.formalStructureParent,
}
REVIEW = ROOT / "formal/reviews-v11.json"
OBSERVATION_POLICY = ROOT / "formal/declaration-observation-policy.json"
CANONICAL = ROOT / "dist/formal-sciences.ttl"
CANONICAL_MAPPINGS = ROOT / "dist/source-alignments.trig"
NOTICE = ROOT / "formal/NOTICE.md"
APACHE = ROOT / "sources/ontomath-pro/LICENSE"
ALIGNMENT_ROLES = {
    "definition": V.hasFormalization,
    "implementation": V.hasFormalImplementation,
    "property": V.hasFormalPropertyWitness,
    "correctness": V.hasFormalCorrectnessResult,
    "alternative": V.hasAlternativeFormalization,
    "related": V.hasRelatedFormalDeclaration,
}


def encoded(row):
    return json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def rows(path):
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            yield json.loads(line)


def source_iri(source, rev):
    return URIRef(f"{FORMAL}{quote(source, safe='')}/revision/{rev}")


def module_iri(source, rev, module):
    return URIRef(f"{source_iri(source, rev)}/module/{quote(module, safe='')}")


def input_runs(roots):
    runs = {}
    for root in roots:
        for path in sorted(root.glob("*/extraction.json")):
            report = read(path)
            key = (report["source"], report["revision"])
            if key in runs:
                raise ValueError(f"Multiple input runs for {key}")
            runs[key] = path, report
    if not runs:
        raise ValueError("No formal extraction reports found")
    return runs


def create_catalog(db):
    db.executescript("""
        CREATE TABLE declarations (
            source TEXT NOT NULL, revision TEXT NOT NULL, name TEXT NOT NULL,
            module TEXT NOT NULL, kind TEXT NOT NULL, statement TEXT NOT NULL,
            fingerprint TEXT NOT NULL, documentation TEXT, private INTEGER NOT NULL,
            internal INTEGER NOT NULL, structure INTEGER NOT NULL, type_class INTEGER NOT NULL,
            PRIMARY KEY (source, revision, name)
        );
        CREATE INDEX declarations_name ON declarations(name);
        CREATE INDEX declarations_module ON declarations(source, revision, module, kind);
        CREATE VIRTUAL TABLE terms USING fts5(name, module, documentation, tokenize='unicode61');
        CREATE TABLE alignments (
            identifier TEXT PRIMARY KEY, source TEXT NOT NULL, revision TEXT NOT NULL,
            name TEXT NOT NULL, concept TEXT NOT NULL, role TEXT NOT NULL,
            state TEXT NOT NULL, rationale TEXT NOT NULL
        );
        CREATE INDEX alignments_concept ON alignments(concept, state);
    """)


def batches(path, report):
    for batch in report["batches"]:
        if "raw" not in batch:
            continue
        raw = path.parent / batch["raw"]
        if checksum(raw) != batch["sha256"]:
            raise ValueError(f"Changed raw extraction: {raw}")
        yield raw, set(batch["modules"])


def auxiliary_signature(row):
    """Only known compiler-generated theorem forms can recur across import views."""
    name = row["name"]
    generated = re.search(r"\.(congr_simp|hcongr_[0-9]+|eq_[0-9]+)$", name) or (
        row["is_generated_or_internal"] and re.search(r"\._simp_[0-9]+$", name))
    if (row["kind"] != "theorem" or row["source_range"] or row["documentation"] or
            not row["body_available"] or not generated):
        return None
    return digest_text(encoded({key: value for key, value in row.items()
                                if key not in {"module", "package_metadata"}}))


def observation_scopes(observations):
    by_name = defaultdict(dict)
    retained = {}
    for row in observations:
        key = row["source"], row["revision"], row["name"]
        canonical = row["retained_module"], row["retained_sha256"]
        alternate = row["excluded_module"]
        if (retained.setdefault(key, canonical) != canonical or alternate == canonical[0] or
                alternate in by_name[key]):
            raise ValueError(f"Inconsistent distinct observation decision: {key}")
        by_name[key][canonical[0]] = ("retained", row)
        by_name[key][alternate] = ("excluded", row)
    return by_name


def index_run(db, path, report, collisions=None):
    source, rev = report["source"], report["revision"]
    selected = set(report["selected"])
    inventory = {mod: {"status": "unavailable", "discovered": None} for mod in selected}
    seen = set()
    generated = {}
    collisions = collisions or {}
    if len(selected) != len(report["selected"]) or not selected <= set(report["eligible"]):
        raise ValueError(f"Invalid selection for {source}")
    for raw, planned in batches(path, report):
        reported = set()
        for row in rows(raw):
            kind = row["record_type"]
            if kind == "environment_owner":
                continue
            module = row["module"]
            if module not in planned:
                raise ValueError(f"Unplanned module in extraction: {module}")
            if kind in {"module_inventory", "module_unavailable"}:
                if module in seen:
                    raise ValueError(f"Module reported twice: {module}")
                seen.add(module)
                reported.add(module)
                if kind == "module_inventory":
                    if (row["source"], row["revision"]) != (source, rev):
                        raise ValueError(f"Wrong module owner: {module}")
                    inventory[module] = {"status": "processed", "discovered": row["discovered"],
                                         "imported": 0, "failed": 0, "excluded": 0,
                                         "imports": row["imports"],
                                         "shadowed_module_entries": row["shadowed_module_entries"]}
                continue
            entry = inventory[module]
            if entry["status"] != "processed":
                raise ValueError(f"Missing compiled inventory for {module}")
            if kind == "declaration_failure":
                entry["failed"] += 1
                entry.setdefault("errors", []).append({"name": row["name"], "error": row["error"]})
                continue
            if kind != "formal_declaration" or (row["source"], row["revision"]) != (source, rev):
                raise ValueError(f"Unexpected record in {module}")
            fingerprint = digest_text(row["elaborated_type"])
            name = row["name"]
            scoped = collisions.get((source, rev, name), {}).get(module)
            if scoped:
                side, decision = scoped
                observed = digest_text(encoded(row))
                if observed != decision[side + "_sha256"]:
                    raise ValueError(f"Reviewed distinct declaration observation changed: {name} in {module}")
                if side == "excluded":
                    entry["excluded"] += 1
                    entry.setdefault("distinct_observations", []).append({
                        "name": name, "record_sha256": observed, "retained_module": decision["retained_module"],
                        "reason": decision["reason"], "record": row,
                    })
                    continue
            auxiliary = auxiliary_signature(row)
            previous = generated.get(name)
            if previous is not None and auxiliary == previous[0] and previous[1] not in planned:
                entry["excluded"] += 1
                entry.setdefault("duplicate_observations", []).append({
                    "name": name, "retained_module": previous[1], "record_sha256": auxiliary,
                    "reason": "identical generated theorem observed in separate import batches",
                })
                continue
            try:
                cursor = db.execute("INSERT INTO declarations VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                                    (source, rev, name, module, row["kind"], row["elaborated_type"],
                                     fingerprint, row["documentation"], row["is_private"],
                                     row["is_generated_or_internal"], row["is_structure"], row["is_type_class"]))
            except sqlite3.IntegrityError as error:
                raise ValueError(f"Conflicting declaration identity: {source}@{rev} {name} in {module}") from error
            if auxiliary is not None:
                generated[name] = auxiliary, module
            db.execute("INSERT INTO terms(rowid,name,module,documentation) VALUES (?,?,?,?)",
                       (cursor.lastrowid, row["name"], module, row["documentation"]))
            entry["imported"] += 1
        if reported != planned:
            raise ValueError(f"Truncated native module inventory in {raw}")
    for mod, entry in inventory.items():
        if entry["status"] == "processed":
            if entry["discovered"] != sum(entry[field] for field in ("imported", "excluded", "failed")):
                raise ValueError(f"Declaration accounting does not reconcile: {mod}")
    for batch in report["batches"]:
        if batch["returncode"]:
            for mod in batch["modules"]:
                inventory[mod] = {"status": "failed-import", "discovered": None, "log": batch["log"]}
    for mod in set(report["eligible"]) - selected:
        inventory[mod] = {"status": "outside-selection", "discovered": None}
    return inventory


class Compressed:
    def __init__(self, stack, path):
        self.path = path
        self.file = stack.enter_context(path.open("wb"))
        self.stream = stack.enter_context(gzip.GzipFile(filename="", mode="wb", fileobj=self.file,
                                                      compresslevel=3, mtime=0))
        self.logical = hashlib.sha256()
        self.count = 0
        self.size = 0
        self.buffer = bytearray()
        stack.callback(self.flush)

    def line(self, content):
        data = (content + "\n").encode("utf-8")
        self.buffer.extend(data)
        self.count += 1
        self.size += len(data)
        if len(self.buffer) >= 65536:
            self.flush()

    def flush(self):
        self.stream.write(self.buffer)
        self.logical.update(self.buffer)
        self.buffer.clear()

    def info(self, root):
        return {"path": self.path.relative_to(root).as_posix(), "sha256": checksum(self.path),
                "logical_sha256": self.logical.hexdigest(), "lines": self.count,
                "bytes": self.path.stat().st_size, "logical_bytes": self.size}


def emit(sink, subj, predicate, obj, graph=ASSERTED_GRAPH):
    sink.line(_quad(subj, predicate, obj, graph))


def verify_status(row):
    if row.get("formal_system") == "Metamath":
        if row["explicit_axiom"]:
            return "metamath-axiomatic-entry"
        return "metamath-proof-verified" if row["native_proof_verified"] else "metamath-proof-unverified"
    if row.get("formal_system") == "Rocq":
        if row["explicit_axiom"]:
            return "rocq-explicit-axiom"
        if row["kind"] != "theorem":
            return "rocq-compiled-declaration"
        if row["direct_admission"]:
            return "rocq-theorem-with-self-assumption"
        return ("rocq-compiled-theorem-with-global-assumptions" if row["transitive_axioms"] else
                "rocq-compiled-theorem-closed-under-global-context")
    if row["explicit_axiom"]:
        return "explicit-axiom"
    if row["direct_admission"]:
        return "direct-admitted-dependency"
    if "sorryAx" in row["transitive_axioms"]:
        return "transitive-admitted-dependency"
    if row["kind"] == "theorem":
        return "compiled-theorem-with-body" if row["body_available"] else "compiled-theorem-body-unavailable"
    return "compiled-declaration"


def module_role(source, module):
    if source == "lean-core":
        if module.startswith("Init."):
            return "foundation-and-runtime"
        role = module.split(".")[1] if "." in module else ""
        return {
            "Compiler": "compiler", "Elab": "elaborator", "Meta": "metaprogramming",
            "Parser": "parser", "PrettyPrinter": "presentation", "Server": "infrastructure",
            "Environment": "kernel-interface", "Kernel": "kernel-interface",
        }.get(role, "lean-infrastructure")
    if source == "lean-std":
        if module.startswith("Std.Tactic."):
            return "automated-reasoning"
        if module.startswith("Std.Data."):
            return "standard-data-structures"
        return "standard-library"
    return "library"


def write_declaration(row, rdf, text, module, resolve, external, stats, *, mathematical_status="unknown"):
    source, rev, name = row["source"], row["revision"], row["name"]
    stable = URIRef(declaration_id(source, name))
    version = URIRef(revision_id(source, rev, name))
    row.pop("body", None)
    row["stable_id"] = str(stable)
    row["revision_id"] = str(version)
    row["statement_fingerprint"] = digest_text(row["elaborated_type"])
    row["verification_status"] = verify_status(row)
    row["independently_rechecked"] = row.get("native_proof_verified", False)
    row["mathematical_status"] = mathematical_status
    if row.get("formal_system") == "Metamath":
        proof = row["native_proof_sha256"]
        row["body_fingerprint"] = "metamath-proof-sha256:" + proof if proof else None
        emit(rdf, version, V.formalProofSystem, Literal("Metamath"))
    elif row.get("formal_system") == "Rocq":
        row["body_fingerprint"] = None
        emit(rdf, version, V.formalProofSystem, Literal("Rocq"))
    else:
        row["body_fingerprint"] = ("lean-expr-hash64:" + row["body_hash64"]
                                   if row["body_available"] else None)
    row["module_role"] = module_role(source, row["module"])
    text.line(encoded(row))
    for s, p, o in [
        (stable, RDF.type, V.FormalDeclaration), (stable, DCTERMS.identifier, Literal(name)),
        (stable, V.hasFormalRevision, version), (version, RDF.type, V.FormalDeclarationRevision),
        (version, V.formalDeclaredIn, module), (version, DCTERMS.hasVersion, Literal(rev)),
        (version, V.formalDeclarationKind, Literal(row["kind"])),
        (version, V.formalStatementText, Literal(row["elaborated_type"])),
        (version, V.formalStatementFingerprint, Literal(row["statement_fingerprint"])),
        (version, V.formalVerificationStatus, Literal(row["verification_status"])),
        (version, V.formalMathematicalStatus, Literal(row["mathematical_status"])),
    ]:
        emit(rdf, s, p, o)
    emit(rdf, version, PROV.wasDerivedFrom, module, PROVENANCE_GRAPH)
    if row["body_fingerprint"]:
        emit(rdf, version, V.formalBodyFingerprint, Literal(row["body_fingerprint"]))
    if row["documentation"]:
        emit(rdf, version, DCTERMS.description, Literal(row["documentation"]))
    if row["source_range"]:
        emit(rdf, version, V.formalSourceLocation, Literal(encoded(row["source_range"])), PROVENANCE_GRAPH)
    families = {**RELATIONS, "value_dependencies": (
        V.formalProofDependsOn if row["kind"] == "theorem" else V.formalDefinitionDependsOn)}
    for field, predicate in families.items():
        for dep in sorted(set(row[field])):
            target, state, owner = resolve(dep)
            emit(rdf, version, predicate, target)
            stats["dependencies"][str(predicate).rsplit("/", 1)[-1]] += 1
            stats["target_states"][state] += 1
            if state != "imported" and target not in external:
                external.add(target)
                emit(rdf, target, RDF.type, V.ExternalFormalReference)
                emit(rdf, target, DCTERMS.identifier, Literal(dep))
                emit(rdf, target, V.formalReferenceStatus, Literal(state))
                if owner:
                    emit(rdf, target, DCTERMS.isPartOf, owner, PROVENANCE_GRAPH)
    stats["kinds"][row["kind"]] += 1
    stats["verification"][row["verification_status"]] += 1
    stats["module_roles"][row["module_role"]] += 1
    for field in ("body_available", "source_range", "documentation", "is_private",
                  "is_generated_or_internal", "is_structure", "is_type_class", "opaque"):
        stats["metadata"][field] += bool(row[field])


def module_owners(context):
    result = {}
    for source, pin in context.items():
        for module in pin["modules"]:
            owner = source, pin["revision"]
            if module in result and result[module] != owner:
                raise ValueError(f"Conflicting owners for compiled module {module}")
            result[module] = owner
    return result


def excluded_observation_iri(owner, module, name):
    return URIRef(f"{module_iri(*owner, module)}/excluded-declaration/{quote(name, safe='')}")


def resolver(run_key, context, env_names, planned, local_names, published, aliases=frozenset(),
             excluded=None):
    excluded = excluded or {}
    local_exclusions = {name: planned.intersection(modules) for (source, revision, name), modules in excluded.items()
                        if (source, revision) == run_key}

    @cache
    def resolve(name):
        module = env_names.get(name)
        owner = context.get(module)
        if module is None:
            alternatives = local_exclusions.get(name, set())
            if len(alternatives) > 1:
                raise ValueError(f"Ambiguous native observation without an environment owner: {name}")
            module = next(iter(alternatives), None)
            if module is None and (local_names.get(name) in planned or name in aliases):
                module = local_names[name]
            if module is not None:
                owner = run_key
        if owner and module in excluded.get((*owner, name), ()):
            return (excluded_observation_iri(owner, module, name), "excluded-conflicting-observation",
                    module_iri(*owner, module))
        if owner is not None and name in published.get(owner, ()):
            return URIRef(revision_id(*owner, name)), "imported", None
        if owner:
            status = "outside-publication-scope" if owner in published else "other-pinned-source"
            origin = module_iri(*owner, module)
        else:
            status = "environment-only" if name in env_names else "unresolved-in-environment"
            origin = None
        identity = "/".join(quote(value, safe="") for value in (*owner, name)) if owner else (
            "/".join(quote(value, safe="") for value in (*run_key, env_names.get(name, ""), name)))
        return URIRef(FORMAL + "reference/" + identity), status, origin
    return resolve


def write_run(output, path, report, inventory, published, registry, excluded):
    key = report["source"], report["revision"]
    source, rev = key
    context = module_owners(report["context"])
    local_names = published[key]
    source_reported_open = (set(registry[source].get("source_reported_open", ()))
                            if rev == registry[source]["revision"] else set())
    partitions = []
    stats = {field: Counter() for field in ("dependencies", "target_states", "kinds",
                                          "verification", "metadata", "module_roles")}
    base = output / source / rev
    base.mkdir(parents=True)
    for raw, planned in batches(path, report):
        env_names = {}
        shard = None
        with ExitStack() as stack:
            aliases = {row["name"] for mod in planned for row in inventory[mod].get("duplicate_observations", ())}
            resolve = resolver(key, context, env_names, planned, local_names, published, aliases, excluded)
            for row in rows(raw):
                kind = row["record_type"]
                if kind == "environment_owner":
                    env_names[row["name"]] = row["module"]
                    continue
                if kind == "module_inventory":
                    name = row["module"]
                    prefix = ".".join(name.split(".")[:2])
                    if prefix != shard:
                        stack.close()
                        if shard is not None:
                            partitions.append({"declarations": text.info(output), "rdf": rdf.info(output)})
                        shard = prefix
                        path_stem = base / f"{len(partitions):04d}-{prefix}"
                        text = Compressed(stack, path_stem.with_suffix(path_stem.suffix + ".jsonl.gz"))
                        rdf = Compressed(stack, path_stem.with_suffix(path_stem.suffix + ".nq.gz"))
                        external = set()
                    module = module_iri(*key, name)
                    emit(rdf, module, RDF.type, V.FormalSourceModule)
                    file = report["modules"][name]
                    inventory[name]["rdf_shard"] = rdf.path.relative_to(output).as_posix()
                    if source in {"lean-core", "lean-std"}:
                        file = "src/" + file
                    url = registry[source]["repository"] + f"/blob/{rev}/{quote(file, safe='/')}"
                    emit(rdf, module, PROV.hadPrimarySource, URIRef(url), PROVENANCE_GRAPH)
                    emit(rdf, module, DCTERMS.isPartOf, source_iri(*key), PROVENANCE_GRAPH)
                    emit(rdf, module, DCTERMS.identifier, Literal(name))
                    for dep in row["imports"]:
                        owner = context.get(dep)
                        target = (module_iri(*owner, dep) if owner else URIRef(
                            f"{source_iri(*key)}/environment-module/{quote(dep, safe='')}"))
                        emit(rdf, module, V.formalModuleImports, target)
                        stats["dependencies"]["formalModuleImports"] += 1
                elif kind == "formal_declaration":
                    name = row["name"]
                    if row["module"] in excluded.get((*key, name), ()):
                        alt = excluded_observation_iri(key, row["module"], name)
                        if alt not in external:
                            emit(rdf, alt, RDF.type, V.ExternalFormalReference)
                            emit(rdf, alt, DCTERMS.identifier, Literal(name))
                            emit(rdf, alt, V.formalReferenceStatus, Literal("excluded-conflicting-observation"))
                            emit(rdf, alt, DCTERMS.isPartOf, module, PROVENANCE_GRAPH)
                            external.add(alt)
                        emit(rdf, alt, DCTERMS.identifier, Literal(digest_text(encoded(row))), PROVENANCE_GRAPH)
                    elif local_names[name] == row["module"]:
                        status = "source-reported-open" if name in source_reported_open else "unknown"
                        write_declaration(row, rdf, text, module, resolve, external, stats, mathematical_status=status)
                    else:
                        version = URIRef(revision_id(*key, row["name"]))
                        emit(rdf, version, V.formalAlsoObservedIn, module, PROVENANCE_GRAPH)
        if shard is not None:
            partitions.append({"declarations": text.info(output), "rdf": rdf.info(output)})
    counts = Counter(entry["status"] for entry in inventory.values())
    declarations = {field: sum(entry.get(field) or 0 for entry in inventory.values())
                    for field in ("discovered", "imported", "excluded", "failed")}
    inventory_path = base / "inventory.json"
    write(inventory_path, inventory)
    return {"source": source, "revision": rev, "toolchain": report["toolchain"],
            "complete": counts["processed"] == len(inventory) and not declarations["failed"],
            "license": registry[source]["license"], "repository": registry[source]["repository"],
            "module_inventory": {"path": inventory_path.relative_to(output).as_posix(),
                                 "sha256": checksum(inventory_path)},
            "modules_discovered": len(inventory), "module_states": dict(counts),
            "declarations": declarations, "partitions": partitions, **stats}


def term_key(text):
    spaced = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", text)
    return " ".join(re.findall(r"[^\W_]+", spaced.casefold()))


def candidate_group(module, name, kind, statement, structure, type_class):
    key = term_key(module + " " + name)
    if type_class or structure:
        return "structure"
    if kind == "theorem":
        return "theorem"
    if kind in {"axiom", "recursor", "constructor", "quotient"}:
        return None
    if any(word in key.split() for word in ("sort", "algorithm", "search")):
        return "algorithm-or-implementation"
    if any(word in key.split() for word in ("automata", "machine", "semantics", "syntax")):
        return "computational-model-or-formalism"
    if statement.endswith("Prop"):
        return "property-or-problem"
    if any(word in key.split() for word in ("data", "map", "tree", "array", "list")):
        return "data-structure-or-operation"
    return "formal-definition"


def write_navigation(output, db, sources, registry):
    canonical = Graph().parse(CANONICAL)
    concepts = set(canonical.subjects(RDF.type, SKOS.Concept))
    labels = defaultdict(set)
    mappings = defaultdict(set)
    for predicate in (SKOS.prefLabel, SKOS.altLabel):
        for concept, label in canonical.subject_objects(predicate):
            if concept in concepts and label.language in {None, "en"}:
                labels[term_key(str(label))].add(str(concept).removeprefix(str(C)))
    alignment_source = Dataset()
    alignment_source.parse(CANONICAL_MAPPINGS, format="trig")
    for concept, predicate, target, _ in alignment_source.quads():
        if concept in concepts and predicate in {SKOS.exactMatch, SKOS.closeMatch, RDFS.seeAlso}:
            mappings[str(concept).removeprefix(str(C))].add(str(target))
    ledger = read(REVIEW)
    reviews = [
        dict(zip(ledger["fields"], row, strict=True), source=source, revision=record["revision"])
        for source, record in sorted(ledger["sources"].items())
        for row in record["decisions"]
    ]
    reviews.extend(formal_semantics.formal_alignments())
    keys = {(row["source"], row["revision"]) for row in sources}
    aligned, linked, groups, matched = set(), set(), Counter(), Counter()
    coverage = Counter()
    with ExitStack() as stack:
        rdf = Compressed(stack, output / "navigation.nq.gz")
        candidates = Compressed(stack, output / "semantic-candidates.jsonl.gz")
        for source, rev in sorted(keys):
            uri = source_iri(source, rev)
            metadata = registry[source]
            emit(rdf, uri, RDF.type, V.FormalSourceRevision, PROVENANCE_GRAPH)
            emit(rdf, uri, DCTERMS.identifier, Literal(source), PROVENANCE_GRAPH)
            emit(rdf, uri, DCTERMS.hasVersion, Literal(rev), PROVENANCE_GRAPH)
            emit(rdf, uri, DCTERMS.license, URIRef(metadata["license_url"]), PROVENANCE_GRAPH)
            for key, predicate in (("system", V.formalProofSystem), ("foundation", V.formalFoundation)):
                if key in metadata:
                    emit(rdf, uri, predicate, Literal(metadata[key]), PROVENANCE_GRAPH)
            emit(rdf, uri, PROV.hadPrimarySource, URIRef(f"{metadata['repository']}/tree/{rev}"), PROVENANCE_GRAPH)
        for cls in (V.FormalDeclaration, V.FormalDeclarationRevision, V.ExternalFormalReference,
                    V.FormalSourceRevision, V.FormalSourceModule):
            emit(rdf, cls, RDF.type, RDFS.Class)
        properties = {*ALIGNMENT_ROLES.values(), *RELATIONS.values(), V.candidateFormalization,
                      V.formalModuleImports, V.formalTypeDependsOn, V.formalDefinitionDependsOn,
                      V.formalProofDependsOn, V.formalSourceLocation, V.formalReferenceStatus,
                      V.formalAlsoObservedIn,
                      V.hasFormalRevision, V.formalDeclaredIn, V.formalDeclarationKind,
                      V.formalStatementText, V.formalStatementFingerprint, V.formalBodyFingerprint,
                      V.formalVerificationStatus, V.formalMathematicalStatus,
                      V.formalProofSystem, V.formalFoundation}
        for prop in sorted(properties):
            emit(rdf, prop, RDF.type, RDF.Property)
        for review in reviews:
            key = (review["source"], review["revision"], review["name"])
            concept = C[review["concept"]]
            state = review["state"]
            role = review["role"]
            source = db.execute("SELECT fingerprint FROM declarations WHERE source=? AND revision=? AND name=?",
                                key).fetchone()
            if source is None:
                coverage["review_sources_unavailable"] += 1
                continue
            if source[0] != review["fingerprint"] or concept not in concepts:
                raise ValueError(f"Reviewed formal evidence or canonical endpoint changed: {review['id']}")
            if state not in {"reviewed", "candidate", "rejected"} or role not in ALIGNMENT_ROLES:
                raise ValueError(f"Invalid review disposition: {review['id']}")
            version = URIRef(revision_id(*key))
            predicate = V.candidateFormalization if state == "candidate" else ALIGNMENT_ROLES[role]
            if state != "rejected":
                emit(rdf, concept, predicate, version, ALIGNMENT_GRAPH)
            if state == "reviewed":
                linked.add(concept)
            witness = URIRef(FORMAL + "alignment/" + quote(review["id"], safe=""))
            for p, o in [(RDF.type, PROV.Entity), (RDF.subject, concept), (RDF.predicate, predicate),
                         (RDF.object, version), (DCTERMS.type, Literal(state)),
                         (DCTERMS.identifier, Literal(source[0])), (PROV.wasDerivedFrom, version),
                         (DCTERMS.description, Literal(review["rationale"], lang="en"))]:
                emit(rdf, witness, p, o, PROVENANCE_GRAPH)
            db.execute("INSERT INTO alignments VALUES (?,?,?,?,?,?,?,?)",
                       (review["id"], *key, review["concept"], role, state, review["rationale"]))
            aligned.add((*key, review["concept"]))
            coverage[state] += 1
        for source, revision, name, module, kind, statement, fingerprint, doc, structure, type_class in db.execute("""
            SELECT source,revision,name,module,kind,statement,fingerprint,documentation,structure,type_class
            FROM declarations WHERE private=0 AND internal=0 ORDER BY source,revision,module,name
        """):
            key = source, revision, name
            short = term_key(name.rsplit(".", 1)[-1])
            matches = sorted(concept for concept in labels.get(short, ()) if (*key, concept) not in aligned)
            group = candidate_group(module, name, kind, statement, structure, type_class)
            if not group or not (matches or doc or type_class or structure):
                continue
            groups[group] += 1
            matched["label_hints"] += len(matches)
            candidates.line(encoded({"state": "candidate", "group": group, "source": source,
                                     "revision": revision, "name": name, "module": module, "kind": kind,
                                     "formal_id": revision_id(*key), "fingerprint": fingerprint,
                                     "statement": statement, "documentation": doc,
                                     "canonical_label_hints": matches,
                                     "existing_external_ids": {m: sorted(mappings[m])
                                                               for m in matches if mappings[m]}}))
    return {"rdf": rdf.info(output), "candidates": candidates.info(output),
            "decisions": dict(coverage), "reviewed_concepts": len(linked),
            "groups": dict(groups), **matched}


def build(raw_roots, output, *, require_complete=False, rebuild=False):
    registry = read(SOURCES)["sources"]
    runs = input_runs(raw_roots)
    for source, rev in runs:
        pin = registry[source]
        if rev not in {pin["revision"], pin.get("historical_evidence_revision")}:
            raise ValueError(f"Unknown source revision {source}@{rev}")
    licenses = [("NOTICE.md", NOTICE), ("Apache-2.0.txt", APACHE)]
    if any(source == "metamath-set-mm" for source, _ in runs):
        licenses.append(("CC0-1.0.txt", ROOT / "formal/metamath-CC0-1.0.txt"))
    if any(source == "rocq-undecidability" for source, _ in runs):
        licenses.append(("MPL-2.0.txt", ROOT / "formal/rocq-undecidability-MPL-2.0.txt"))
    inputs = [
        [key, {field: report[field] for field in ("toolchain", "modules", "context",
                                                "selected", "missing_compiled_artifact")},
         [{field: batch.get(field) for field in ("modules", "sha256", "returncode")}
          for batch in report["batches"]]]
        for key, (path, report) in sorted(runs.items())
    ]
    input_digest = digest_text(encoded([inputs, *[checksum(p) for p in
        (Path(__file__), SOURCES, REVIEW, OBSERVATION_POLICY, CANONICAL, CANONICAL_MAPPINGS,
         formal_semantics.DECISIONS, formal_semantics.EVIDENCE, *(path for _, path in licenses))]]))
    output.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    if not rebuild and (output / "current.json").exists():
        current = generation_path(output)
        old = read(current / "manifest.json")
        if old.get("input_digest") == input_digest:
            if require_complete and any(not source["complete"] for source in old["sources"]):
                raise ValueError("At least one source inventory is incomplete")
            for path, report in runs.values():
                list(batches(path, report))
            check(current, parse_rdf=False)
            return {"generation": current.name, "reused": True,
                    "total_seconds": round(time.monotonic() - started, 3)}
    with tempfile.TemporaryDirectory(dir=output, prefix=".build-") as temp:
        stage = Path(temp) / "generation"
        stage.mkdir()
        observations = read(OBSERVATION_POLICY)["decisions"]
        collisions = observation_scopes(observations)
        excluded = {key: frozenset(module for module, (side, _) in scopes.items() if side == "excluded")
                    for key, scopes in collisions.items()}
        with closing(sqlite3.connect(stage / "catalog.sqlite3")) as db:
            create_catalog(db)
            inventories = {key: index_run(db, *record, collisions) for key, record in runs.items()}
            db.commit()
            indexed = time.monotonic()
            published = defaultdict(dict)
            for source, revision, name, module in db.execute("SELECT source,revision,name,module FROM declarations"):
                published[(source, revision)][name] = module
            serialize_started = time.monotonic()
            sources = [write_run(stage, *runs[key], inventories[key], published, registry, excluded)
                       for key in sorted(runs)]
            serialized = time.monotonic()
            if require_complete and any(not row["complete"] for row in sources):
                raise ValueError("At least one source inventory is incomplete")
            navigation = write_navigation(stage, db, sources, registry)
            db.commit()
            navigated = time.monotonic()
        rights = []
        for name, origin in licenses:
            shutil.copyfile(origin, stage / name)
            rights.append({"path": name, "sha256": checksum(stage / name)})
        manifest = {"contract": CONTRACT, "profile": PARTITION_PROFILE, "input_digest": input_digest,
                    "development_milestone": read(formal_semantics.DECISIONS)["milestone"],
                    "canonical_binding": {"asserted_sha256": checksum(CANONICAL),
                                          "source_alignments_sha256": checksum(CANONICAL_MAPPINGS),
                                          "formal_review_sha256": checksum(formal_semantics.DECISIONS)},
                    "sources": sources, "navigation": navigation, "rights": rights,
                    "catalog": {"path": "catalog.sqlite3",
                                                    "sha256": checksum(stage / "catalog.sqlite3")}}
        write(stage / "manifest.json", manifest)
        generation = checksum(stage / "manifest.json")
        target = output / generation
        if target.exists():
            check(target, parse_rdf=False)
        else:
            try:
                stage.rename(target)
            except OSError:
                if not target.exists():
                    raise
                check(target, parse_rdf=False)
        atomic_write(output / "current.json", {"generation": generation})
    return {"generation": generation, "index_seconds": round(indexed - started, 3),
            "rdf_and_jsonl_seconds": round(serialized - serialize_started, 3),
            "navigation_seconds": round(navigated - serialized, 3),
            "total_seconds": round(time.monotonic() - started, 3),
            "sources": [{k: v for k, v in row.items() if k != "partitions"} for row in sources]}


def generation_path(path):
    if not (path / "manifest.json").is_file():
        digest = read(path / "current.json")["generation"]
        path = path / digest
        if checksum(path / "manifest.json") != digest:
            raise ValueError("Generation manifest hash differs from current pointer")
    return path


def check(path, *, parse_rdf=True):
    root = generation_path(path)
    manifest = read(root / "manifest.json")
    if (manifest["contract"], manifest["profile"]) != (CONTRACT, PARTITION_PROFILE):
        raise ValueError("Unsupported formal corpus")

    def checked(item):
        file = root / item["path"]
        if checksum(file) != item["sha256"]:
            raise ValueError(f"Corpus artifact checksum differs: {file}")
        return file

    catalog = checked(manifest["catalog"])
    for rights in manifest["rights"]:
        checked(rights)
    with closing(sqlite3.connect(catalog.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        if parse_rdf and db.execute("PRAGMA quick_check").fetchone() != ("ok",):
            raise ValueError("Formal declaration catalog integrity check failed")
        indexed = dict(((source, revision), count) for source, revision, count in db.execute(
            "SELECT source,revision,count(*) FROM declarations GROUP BY source,revision"))
    total = Counter()
    for source in manifest["sources"]:
        inventory = read(checked(source["module_inventory"]))
        if len(inventory) != source["modules_discovered"]:
            raise ValueError("Module inventory count differs")
        for module, record in inventory.items():
            if record["status"] == "processed" and record["discovered"] != sum(
                    record[k] for k in ("imported", "excluded", "failed")):
                raise ValueError(f"Module reconciliation differs for {module}")
        if (dict(Counter(row["status"] for row in inventory.values())) != source["module_states"] or
                any(source["declarations"][key] != sum(row.get(key) or 0 for row in inventory.values())
                    for key in ("discovered", "imported", "excluded", "failed"))):
            raise ValueError(f"Source reconciliation differs for {source['source']}")
        count = 0
        for partition in source["partitions"]:
            for key, artifact in partition.items():
                file = checked(artifact)
                if not parse_rdf:
                    continue
                logical = hashlib.sha256()
                lines, size = 0, 0
                with gzip.open(file, "rb") as stream:
                    for line in stream:
                        logical.update(line)
                        lines += 1
                        size += len(line)
                if (logical.hexdigest(), lines, size) != (
                        artifact["logical_sha256"], artifact["lines"], artifact["logical_bytes"]):
                    raise ValueError(f"Logical content differs: {file}")
                if key == "rdf":
                    with gzip.open(file, "rb") as stream:
                        if sum(1 for _ in pyoxigraph.parse(stream, format=pyoxigraph.RdfFormat.N_QUADS)) != lines:
                            raise ValueError(f"RDF statement count differs: {file}")
            count += partition["declarations"]["lines"]
            total["rdf_statements"] += partition["rdf"]["lines"]
        if count != source["declarations"]["imported"] or count != indexed.pop(
                (source["source"], source["revision"]), 0):
            raise ValueError(f"Partition counts disagree for {source['source']}")
        total["declarations"] += count
    if indexed:
        raise ValueError("Unregistered source revisions in the catalog")
    for role in ("rdf", "candidates"):
        artifact = manifest["navigation"][role]
        file = checked(artifact)
        if parse_rdf:
            with gzip.open(file, "rb") as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() != artifact["logical_sha256"]:
                    raise ValueError(f"Navigation data differs: {file}")
            if role == "rdf":
                with gzip.open(file, "rb") as stream:
                    if sum(1 for _ in pyoxigraph.parse(stream, format=pyoxigraph.RdfFormat.N_QUADS)) != artifact["lines"]:
                        raise ValueError(f"Navigation RDF count differs: {file}")
        total["candidate_declarations" if role == "candidates" else "rdf_statements"] += artifact["lines"]
    return dict(total)


def search(args):
    if args.limit <= 0:
        raise ValueError("Search limit must be positive")
    root = generation_path(args.corpus).resolve()
    with closing(sqlite3.connect((root / "catalog.sqlite3").as_uri() + "?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        projection = "d.source,d.revision,d.name,d.module,d.kind,d.statement,d.fingerprint"
        join = "a.source=d.source AND a.revision=d.revision AND a.name=d.name"
        if args.concept:
            sql = f"""SELECT {projection},a.concept,a.role,a.state,a.rationale
                      FROM alignments a JOIN declarations d ON {join} WHERE a.concept=?
                      ORDER BY a.state,a.role,d.source,d.revision,d.name LIMIT ?"""
            params = (args.concept.removeprefix(str(C)), args.limit)
        elif args.declaration:
            sql = f"""SELECT {projection},a.concept,a.role,a.state,a.rationale
                      FROM declarations d LEFT JOIN alignments a ON {join} WHERE d.name=?
                      ORDER BY d.source,d.revision,a.state,a.concept LIMIT ?"""
            params = (args.declaration, args.limit)
        else:
            sql = f"""SELECT {projection},d.documentation
                      FROM terms JOIN declarations d ON terms.rowid=d.rowid WHERE terms MATCH ?
                      ORDER BY rank,d.source,d.revision,d.name LIMIT ?"""
            params = (args.terms, args.limit)
        return [dict(row) | {"formal_id": revision_id(row["source"], row["revision"], row["name"])}
                for row in db.execute(sql, params)]

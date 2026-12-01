"""Generate a checksum-bound reviewed evidence projection, not a new corpus."""
import argparse
import gzip
import json
from pathlib import Path
from rdflib import Dataset, Graph, RDF, SKOS, URIRef
from rdflib.namespace import DCTERMS, PROV
from pipeline.common import V, checksum, read, write
from pipeline.formal_partitions import ALIGNMENT_ROLES, CONTRACT, module_iri
from pipeline.formal import FORMAL, declaration_id, revision_id, digest_text, ALIGNMENT_GRAPH, PROVENANCE_GRAPH
from pipeline.package_check import verify

PROFILE = "curricula.formal-consumption/v1"
FIELDS = ("stable_id", "revision_id", "source", "revision", "name", "module", "kind",
          "elaborated_type", "statement_fingerprint", "documentation", "source_range",
          "verification_status", "mathematical_status", "direct_admission", "explicit_axiom",
          "independently_rechecked", "body_available", "body_fingerprint",
          "universe_parameters", "is_structure", "is_type_class", "formal_system",
          "transitive_axioms", "type_dependencies", "value_dependencies")
DEPENDENCIES = (V.formalTypeDependsOn, V.formalProofDependsOn,
                V.formalDefinitionDependsOn, V.formalUsesAxiom)

def checked(root, entry):
    root = root.resolve()
    path = root / entry["path"]
    if (not path.is_relative_to(root) or not path.is_file() or path.resolve() != path
            or checksum(path) != entry["sha256"]):
        raise ValueError(f"Missing or modified corpus file: {entry['path']}")
    return path

def build(package, canonical_digest, corpus, generation, output):
    if output.exists() and any(output.iterdir()):
        raise ValueError("Projection output must be empty")
    if checksum(corpus / "manifest.json") != generation:
        raise ValueError("Corpus generation mismatch")
    manifest = read(corpus / "manifest.json")
    if manifest["contract"] != CONTRACT:
        raise ValueError("Unsupported corpus contract")
    verify(package, canonical_digest)
    canonical = read(package / "manifest.json")
    binding = manifest["canonical_binding"]
    if (binding["asserted_sha256"] != canonical["artifacts"]["formal-sciences.ttl"]
            or binding["source_alignments_sha256"] != canonical["artifacts"]["source-alignments.trig"]):
        raise ValueError("Incompatible canonical package and formal corpus")
    concepts = set(Graph().parse(package / "formal-sciences.ttl").subjects(RDF.type, SKOS.Concept))
    nav = Dataset()
    with gzip.open(checked(corpus, manifest["navigation"]["rdf"]), "rb") as f:
        nav.parse(f, format="nquads")
    prov = nav.graph(PROVENANCE_GRAPH)
    links = nav.graph(ALIGNMENT_GRAPH)
    roles = {value: key for key, value in ALIGNMENT_ROLES.items()}
    alignments = []
    fingerprints = {}
    for witness in prov.subjects(DCTERMS.type, None):
        if str(prov.value(witness, DCTERMS.type)) != "reviewed":
            continue
        concept, predicate, target = (prov.value(witness, p) for p in (RDF.subject, RDF.predicate, RDF.object))
        fingerprint = str(prov.value(witness, DCTERMS.identifier))
        rationale = prov.value(witness, DCTERMS.description)
        if (concept not in concepts or predicate not in roles or (concept,predicate,target) not in links
                or not isinstance(target, URIRef) or rationale is None):
            raise ValueError(f"Invalid reviewed witness: {witness}")
        if fingerprints.setdefault(str(target), fingerprint) != fingerprint:
            raise ValueError(f"Conflicting reviewed fingerprints: {target}")
        alignments.append(dict(id=str(witness), concept=str(concept), predicate=str(predicate),
                               role=roles[predicate], revision_id=str(target), fingerprint=fingerprint,
                               state="reviewed", rationale=str(rationale)))
    if (len(alignments) != manifest["navigation"]["decisions"]["reviewed"]
            or len({a["concept"] for a in alignments}) != manifest["navigation"]["reviewed_concepts"]):
        raise ValueError("Reviewed navigation count mismatch")
    declarations = {}
    for source in manifest["sources"]:
        prefix = str(module_iri(source["source"],source["revision"],"")).split("/module/")[0]+"/declaration/"
        targets = {key for key in fingerprints if key.startswith(prefix)}
        if not targets:
            continue
        for partition in source["partitions"]:
            selected = []
            with gzip.open(checked(corpus, partition["declarations"]), "rt", encoding="utf-8") as f:
                for line in f:
                    row = json.loads(line)
                    key = row["revision_id"]
                    if key not in targets:
                        continue
                    if (key in declarations or row["source"] != source["source"]
                            or row["revision"] != source["revision"]
                            or key != revision_id(row["source"],row["revision"],row["name"])
                            or row["stable_id"] != declaration_id(row["source"],row["name"])
                            or digest_text(row["elaborated_type"]) != fingerprints[key]
                            or row["statement_fingerprint"] != fingerprints[key]):
                        raise ValueError(f"Invalid declaration identity or statement: {key}")
                    result = {field: row.get(field) for field in FIELDS}
                    result["rdf_shard"] = partition["rdf"]
                    result["declaration_shard"] = partition["declarations"]
                    result["license"] = source["license"]
                    result["repository"] = source["repository"]
                    result["formal_system"] = str(prov.value(URIRef(prefix.removesuffix("/declaration/")), V.formalProofSystem) or "") or None
                    declarations[key] = result
                    selected.append(result)
            if not selected:
                continue
            # Retain exact RDF-resolved direct edges and pinned module URLs; never
            # guess a revision from a native dependency name.
            subjects = {("<"+r["revision_id"]+">").encode() for r in selected}
            subjects.update(("<"+str(module_iri(r["source"],r["revision"],r["module"]))+">").encode() for r in selected)
            graph = Dataset()
            references = {}
            status_predicate = ("<"+str(V.formalReferenceStatus)+">").encode()
            with gzip.open(checked(corpus, partition["rdf"]), "rb") as stream:
                lines = []
                for line in stream:
                    subject, predicate, rest = line.split(b" ",2)
                    if subject in subjects:
                        lines.append(line)
                    elif predicate == status_predicate:
                        references[subject] = line
            graph.parse(data=b"".join(lines).decode("utf-8"),format="nquads")
            status_cache = {}
            for r in selected:
                node = URIRef(r["revision_id"])
                module = module_iri(r["source"],r["revision"],r["module"])
                r["source_url"] = str(graph.graph(PROVENANCE_GRAPH).value(module,PROV.hadPrimarySource) or "") or None
                edges = sorted(
                    (dict(predicate=str(p),target=str(o)) for s,p,o,g in graph.quads((node,None,None,None))
                     if p in DEPENDENCIES and isinstance(o,URIRef)),
                    key=lambda x:(x["predicate"],x["target"]))
                for edge in edges:
                    target = edge["target"]
                    raw = references.get(("<"+target+">").encode())
                    if raw is not None:
                        if target not in status_cache:
                            reference_graph = Dataset()
                            reference_graph.parse(data=raw.decode("utf-8"),format="nquads")
                            status, = [str(o) for _,_,o,_ in reference_graph.quads(
                                (URIRef(target),V.formalReferenceStatus,None,None))]
                            status_cache[target] = status
                        edge["reference_status"] = status_cache[target]
                    elif target.startswith(FORMAL+"reference/"):
                        raise ValueError(f"Missing reference status: {target}")
                    else:
                        edge["reference_status"] = "imported"
                r["dependencies"] = edges
                if not r["source_url"]:
                    raise ValueError(f"Missing source module provenance: {node}")
            if targets <= declarations.keys():
                break
    if declarations.keys() != fingerprints.keys():
        raise ValueError(f"Unresolved reviewed revisions: {sorted(fingerprints.keys()-declarations.keys())}")
    output.mkdir(parents=True, exist_ok=True)
    data = {"alignments":sorted(alignments,key=lambda x:x["id"]),
            "declarations":[declarations[k] for k in sorted(declarations)]}
    write(output / "reviewed.json",data)
    # Copy the existing source rights files alongside derived data.
    import shutil
    for entry in manifest["rights"]:
        shutil.copyfile(checked(corpus,entry),output / entry["path"])
    write(output / "manifest.json",{
        "contract":PROFILE,"scope":"reviewed-evidence-only",
        "canonical_manifest_sha256":canonical_digest,"canonical_binding":binding,
        "corpus_generation":generation,"corpus_contract":CONTRACT,
        "corpus_declarations":sum(s["declarations"]["imported"] for s in manifest["sources"]),
        "reviewed_alignments":len(alignments),"reviewed_concepts":len({a["concept"] for a in alignments}),
        "projected_declarations":len(declarations),
        "artifacts":{p.name:checksum(p) for p in sorted(output.iterdir()) if p.is_file() and p.name!="manifest.json"}
    })
    return read(output / "manifest.json")

def pack(directory, archive):
    """Package the six projected files without path, owner or time variability."""
    import tarfile
    expected = {"manifest.json", *read(directory / "manifest.json")["artifacts"]}
    if {p.name for p in directory.iterdir()} != expected:
        raise ValueError("Unexpected projection file roster")
    with archive.open("xb") as raw:
        with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as compressed:
            with tarfile.open(fileobj=compressed, mode="w", format=tarfile.PAX_FORMAT) as tar:
                for file in sorted(directory.iterdir()):
                    info = tarfile.TarInfo(file.name)
                    info.size = file.stat().st_size
                    info.mode = 0o644
                    with file.open("rb") as stream:
                        tar.addfile(info, stream)

if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("package",type=Path)
    p.add_argument("canonical_digest")
    p.add_argument("corpus",type=Path)
    p.add_argument("generation")
    p.add_argument("output",type=Path)
    p.add_argument("--archive", type=Path)
    args=p.parse_args()
    archive=args.archive
    del args.archive
    print(json.dumps(build(**vars(args)),indent=2))
    if archive:
        pack(args.output, archive)

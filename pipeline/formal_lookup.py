"""Offline, bounded exact-revision lookup in explicitly restored corpus shards.

This is an operator tool, not a public HTTP handler or a full corpus index.
A miss is never evidence that the declaration does not exist globally.
"""
import argparse
import gzip
import json
from pathlib import Path
from rdflib import Dataset, URIRef
from rdflib.namespace import PROV
from pipeline.common import checksum, read
from pipeline.formal import declaration_id, revision_id, digest_text, PROVENANCE_GRAPH
from pipeline.formal_partitions import CONTRACT, module_iri
from pipeline.formal_consumer import checked, FIELDS

MAX_SHARDS = 8
MAX_LOGICAL_BYTES = 256 * 1024 * 1024

def lookup(corpus, generation, target, shards):
    if checksum(corpus / "manifest.json") != generation:
        raise ValueError("Corpus generation mismatch")
    manifest = read(corpus / "manifest.json")
    if manifest["contract"] != CONTRACT:
        raise ValueError("Unsupported corpus contract")
    if not shards or len(shards) > MAX_SHARDS or len(set(shards)) != len(shards):
        raise ValueError("Select 1–8 distinct declaration shards")
    entries = {p["declarations"]["path"]: (source, p)
               for source in manifest["sources"] for p in source["partitions"]}
    if any(shard not in entries for shard in shards):
        raise ValueError("Shard absent from the pinned manifest")
    selected = [entries[s] for s in shards]
    if sum(p["declarations"]["logical_bytes"] + p["rdf"]["logical_bytes"]
           for _, p in selected) > MAX_LOGICAL_BYTES:
        raise ValueError("Selected logical shard size exceeds 256 MiB")
    unavailable = []
    matches = []
    for source, part in selected:
        # A missing optional partition differs from a corrupt one.
        if not (corpus / part["declarations"]["path"]).exists() or not (corpus / part["rdf"]["path"]).exists():
            unavailable.append(part["declarations"]["path"])
            continue
        file = checked(corpus, part["declarations"])
        with gzip.open(file, "rt", encoding="utf-8") as stream:
            for line in stream:
                row = json.loads(line)
                if row["revision_id"] != target:
                    continue
                if (row["source"] != source["source"] or row["revision"] != source["revision"]
                        or row["stable_id"] != declaration_id(row["source"], row["name"])
                        or target != revision_id(row["source"], row["revision"], row["name"])
                        or row["statement_fingerprint"] != digest_text(row["elaborated_type"])):
                    raise ValueError("Invalid native declaration identity")
                module = module_iri(row["source"], row["revision"], row["module"])
                subject = ("<" + str(module) + "> ").encode()
                graph = Dataset()
                with gzip.open(checked(corpus, part["rdf"]), "rb") as rdf:
                    graph.parse(data=b"".join(line for line in rdf if line.startswith(subject)).decode("utf-8"),format="nquads")
                url = graph.graph(PROVENANCE_GRAPH).value(module,PROV.hadPrimarySource)
                if url is None:
                    raise ValueError("Missing native module provenance")
                result = {field: row.get(field) for field in FIELDS
                          if field not in ("type_dependencies","value_dependencies","transitive_axioms")}
                result.update(source_url=str(url),repository=source["repository"],license=source["license"])
                # Source proof system is from the checksummed RDF navigation,
                # not a guessed mapping from library names.
                nav = Dataset()
                with gzip.open(checked(corpus,manifest["navigation"]["rdf"]),"rb") as f:
                    nav.parse(f,format="nquads")
                from pipeline.common import V
                from pipeline.formal_partitions import source_iri
                system=nav.graph(PROVENANCE_GRAPH).value(source_iri(row["source"],row["revision"]),V.formalProofSystem)
                result["formal_system"]=str(system) if system is not None else None
                matches.append(result)
    if len(matches)>1:
        raise ValueError("Duplicate exact revision in selected shards")
    return {"scope":"selected-local-shards-only", "corpus_generation":generation,
            "availability":"FOUND_NATIVE_DECLARATION" if matches else
                "LOCAL_PARTITION_UNAVAILABLE" if unavailable else "NOT_IN_SELECTED_SHARDS",
            "review_status":"not-evaluated-by-this-lookup",
            "unavailable_shards":unavailable, "declaration":matches[0] if matches else None}

if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("corpus",type=Path)
    p.add_argument("generation")
    p.add_argument("revision")
    p.add_argument("--shard",action="append",required=True)
    args=p.parse_args()
    print(json.dumps(lookup(args.corpus,args.generation,args.revision,args.shard),indent=2))

"""Audit structured article records and export release-bound candidate evidence."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
from urllib.parse import urlsplit

from rdflib import RDF, SKOS, URIRef
from rdflib.namespace import DCTERMS, PROV

from pipeline.common import C, G, V, checksum, read, write
from pipeline.curate.profiles_pass6 import ARTICLE, DATA
from pipeline.curate.relations import statement_for
from pipeline.package_check import verify
from pipeline.pass5_quality import load_dataset

BASELINE = "c8c2b05dc3d52135a9defdc4fe3393ee91942b7416efaa32bd053930b9969110"


def audit(predecessor, candidate, output):
    verify(predecessor, BASELINE)
    digest = checksum(candidate / "manifest.json")
    verify(candidate, digest)
    old, new = load_dataset(predecessor), load_dataset(candidate)
    base, current = (read(p / "manifest.json") for p in (predecessor, candidate))
    for label in ("concepts", "rights"):
        if base[label] != current[label]:
            raise ValueError(f"Pass 6 changed baseline {label}")
    if set(old.quads()) - set(new.quads()) or set(old.graph(G.alignments)) != set(new.graph(G.alignments)):
        raise ValueError("Pass 6 must preserve all baseline quads and source alignments")
    graph, prov = new.graph(G.asserted), new.graph(G.provenance)
    if set(graph.subjects(RDF.type, SKOS.Concept)) != set(old.graph(G.asserted).subjects(RDF.type, SKOS.Concept)):
        raise ValueError("Canonical identities changed")
    for triple in set(graph) - set(old.graph(G.asserted)):
        if triple[1] != SKOS.altLabel or not prov.value(statement_for(triple), DCTERMS.source):
            raise ValueError("Unexpected change to asserted science")
    entries, ledger, stats = defaultdict(list), [], Counter()
    editorial_holds = read(DATA / "review-holds.json")
    historical = {r["legacyRecord"]: r for r in map(json.loads,
                  (DATA.parent / "pass5/formal-reconciliation.jsonl").read_text().splitlines())}
    for resource, value in sorted(prov.subject_objects(V.scientificArticleEntry)):
        row = json.loads(str(value))
        concept = URIRef(row.pop("conceptIri"))
        triple = (concept, V.hasScientificCharacterisation, resource)
        if (row["id"] != str(resource) or row["reviewState"] != "editorial-candidate"
                or triple not in prov or not prov.value(statement_for(triple), DCTERMS.source)
                or str(prov.value(resource, DCTERMS.source)) != row["sourceIri"]
                or prov.value(resource, DCTERMS.subject) != concept
                or urlsplit(row["sourceIri"]).scheme != "https"
                or not row["scopeNote"].strip()
                or not (row.get("text") or row.get("expression"))):
            raise ValueError(f"Bad evidence envelope: {resource}")
        pass6 = str(resource).startswith(ARTICLE)
        if pass6:
            for ref in row.get("legacy", []):
                h = historical["https://curricula.live/knowledge/computing/record/" + ref]
                if C[h["target"]] != concept or h["decision"] == "withheld-audit-defect":
                    raise ValueError(f"Legacy record out of scope: {resource}/{ref}")
        for premise in row.get("derivation", {}).get("premises", []):
            witness = URIRef(premise["assertionIri"])
            if ((resource, PROV.wasDerivedFrom, witness) not in prov or
                    ((witness, RDF.type, RDF.Statement) not in prov and not prov.value(witness, DCTERMS.description))):
                raise ValueError(f"Missing premise witness: {resource}")
        batch_key = str(resource).split("/article/")[-1]
        reason = editorial_holds.pop(batch_key, None)
        decision = "revision-before-authorization" if reason else "ready-for-authorized-review"
        stats[decision] += 1
        stats["new_records" if pass6 else "inherited_records"] += 1
        stats[row["kind"]] += 1
        if row.get("expression"):
            stats["records_with_expression"] += 1
        entries[str(concept)].append(row)
        content = json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
        ledger.append({"id": row["id"], "conceptIri": str(concept), "kind": row["kind"],
                       "manifestSha256": digest, "entryContentSha256": sha256(content).hexdigest(),
                       "sourceIri": row["sourceIri"], "applicability": row["scopeNote"],
                       "reviewDecision": decision, "publicationState": "awaiting-authorized-approval",
                       "assessment": "first-party-editorial-and-structural",
                       "reason": reason or "Scope and knowledge type checked against the text; source and premise identifiers resolve in the publication. Source authority and publication approval require the release reviewer."})
    if editorial_holds:
        raise ValueError(f"Stale review decisions: {list(editorial_holds)}")
    output.mkdir(parents=True, exist_ok=True)
    write(output / "article-review-ledger.json", {"manifestSha256": digest, "records": ledger})
    write(output / "article-candidates.json", {"manifestSha256": digest, "articles": [
        {"conceptIri": c, "manifestSha256": digest, "profile": "curricula-scientific-article/v1", "entries": rows}
        for c, rows in sorted(entries.items())]})
    prefix = current["quality"]["school_pass6"]
    write(output / "quality.json", {"manifestSha256": digest, "previous_manifest": BASELINE,
          "previous_concepts": base["concepts"], "concepts": current["concepts"], "article_concepts": len(entries),
          "article_concepts_with_expression": sum(any(e.get("expression") for e in rr) for rr in entries.values()),
          "review": stats, "placements_inherited": base["quality"]["preuniversity_curriculum"]["placements"],
          "school_batch": prefix})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("predecessor", "candidate", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    audit(args.predecessor, args.candidate, args.output)


if __name__ == "__main__":
    main()

"""Requalify the reviewed-only RC6 projection against a compatible candidate."""

import argparse
from pathlib import Path
import shutil

from rdflib import Dataset, RDF, SKOS, URIRef

from pipeline.common import G, checksum, read, write
from pipeline.curate.formal_semantics import DECISIONS
from pipeline.formal import declaration_id, digest_text, revision_id
from pipeline.formal_consumer import PROFILE, checked, pack
from pipeline.package_check import verify
from pipeline.preuniversity_delta import RC6_MANIFEST

RC6_PROJECTION = "235b48ddc30ca048589784ac508a237328aa0343f01037a221d092f5f4bc94ce"
BINDING = {"asserted_sha256": "formal-sciences.ttl", "source_alignments_sha256": "source-alignments.trig"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def requalify(baseline, candidate, projection, output, *, release="formal-consumption-preuniversity-pass2"):
    verify(baseline, RC6_MANIFEST)
    digest = checksum(candidate / "manifest.json")
    verify(candidate, digest)
    old_meta, new_meta = (read(path / "manifest.json") for path in (baseline, candidate))
    require(checksum(projection / "manifest.json") == RC6_PROJECTION, "RC6 projection pin mismatch")
    manifest = read(projection / "manifest.json")
    require(manifest["contract"] == PROFILE and manifest["canonical_manifest_sha256"] == RC6_MANIFEST,
            "Unexpected RC6 projection profile")
    binding = manifest["canonical_binding"]
    require(all(binding[key] == old_meta["artifacts"][name] for key, name in BINDING.items()),
            "RC6 graph binding mismatch")
    require(binding["formal_review_sha256"] == checksum(DECISIONS), "Formal review decisions changed")
    for field in ("public_exclusions", "withheld_dependent_claims"):
        require(old_meta["rights"][field] == new_meta["rights"][field], f"Rights scope changed: {field}")

    payloads = {name: checked(projection, {"path": name, "sha256": sha})
                for name, sha in manifest["artifacts"].items()}
    review = read(payloads["reviewed.json"])
    by_revision = {}
    for row in review["declarations"]:
        key = row["revision_id"]
        require(key not in by_revision
                and key == revision_id(row["source"], row["revision"], row["name"])
                and row["stable_id"] == declaration_id(row["source"], row["name"])
                and row["statement_fingerprint"] == digest_text(row["elaborated_type"]),
                f"Invalid formal declaration identity: {key}")
        by_revision[key] = row["statement_fingerprint"]
    require(len(by_revision) == manifest["projected_declarations"], "Declaration count mismatch")
    concepts, ids, referenced = set(), set(), set()
    for row in review["alignments"]:
        target = row["revision_id"]
        require(row["state"] == "reviewed" and row["id"] not in ids
                and by_revision.get(target) == row["fingerprint"], "Invalid reviewed formal alignment")
        ids.add(row["id"])
        referenced.add(target)
        concepts.add(URIRef(row["concept"]))
    require(len(ids) == manifest["reviewed_alignments"] and len(concepts) == manifest["reviewed_concepts"]
            and referenced == by_revision.keys(), "Formal alignment roster mismatch")

    old, new = Dataset(), Dataset()
    old.parse(baseline / "formal-sciences.nq", format="nquads")
    new.parse(candidate / "formal-sciences.nq", format="nquads")
    require(set(old.graph(G.alignments)) == set(new.graph(G.alignments)), "Canonical source alignments changed")
    for graph_id in (G.asserted, G.inferred):
        before, after = old.graph(graph_id), new.graph(graph_id)
        require(not any(s in concepts or o in concepts for s, _, o in set(before) ^ set(after)),
                f"Changed canonical context for a projected concept in {graph_id}")
    require(all((node, RDF.type, SKOS.Concept) in new.graph(G.asserted) for node in concepts),
            "Projection target missing from the candidate")

    output.mkdir()
    for name, path in payloads.items():
        shutil.copyfile(path, output / name)
    manifest.update(release=release, canonical_manifest_sha256=digest)
    binding.update({key: new_meta["artifacts"][name] for key, name in BINDING.items()})
    write(output / "manifest.json", manifest)
    return {
        "canonical_manifest_sha256": digest,
        "projection_manifest_sha256": checksum(output / "manifest.json"),
        "predecessor_projection_manifest_sha256": RC6_PROJECTION,
        "corpus_generation": manifest["corpus_generation"],
        "concepts_checked": len(concepts), "reviewed_alignments": len(ids),
        "declarations_checked": len(by_revision),
        "dependency_observations": sum(len(row["dependencies"]) for row in review["declarations"]),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("baseline", "candidate", "projection", "output", "archive", "report"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--release", default="formal-consumption-preuniversity-pass2")
    args = parser.parse_args()
    result = requalify(args.baseline, args.candidate, args.projection, args.output, release=args.release)
    pack(args.output, args.archive)
    result["projection_archive_sha256"] = checksum(args.archive)
    write(args.report, result)

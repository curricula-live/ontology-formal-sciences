"""Compare frozen discovery methods on the same corpus and independently sampled concepts."""
import argparse
from collections import Counter, defaultdict
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sqlite3

from rdflib import Graph, OWL, RDF, SKOS, Literal

from pipeline.common import C, read, write
from pipeline.formal_discovery import tokens
from pipeline.formal_partitions import CANONICAL, generation_path
from pipeline.formal_review_sample import sample


def reviewed_targets(root):
    with closing(sqlite3.connect((root / "catalog.sqlite3").as_uri() + "?mode=ro", uri=True)) as db:
        known = defaultdict(set)
        for concept, source, revision, name in db.execute(
                "SELECT concept,source,revision,name FROM alignments WHERE state='reviewed'"):
            known[concept].add((source, revision, name))
    return known


def cohort(root, salt, excluded):
    graph = Graph().parse(CANONICAL)
    kinds = defaultdict(list)
    known = reviewed_targets(root)
    labels = Counter(tokens(str(label)) for _, label in graph.subject_objects(SKOS.altLabel) if label.language == "en")
    for subject in graph.subjects(RDF.type, SKOS.Concept):
        cid = str(subject).removeprefix(str(C))
        if cid in excluded or (subject, OWL.deprecated, Literal(True)) in graph:
            continue
        scheme = str(graph.value(subject, SKOS.inScheme)).rsplit("/", 1)[-1]
        if scheme not in {"computer-science", "mathematics"}:
            continue
        title = str(graph.value(subject, SKOS.prefLabel))
        aliases = [tokens(str(label)) for label in graph.objects(subject, SKOS.altLabel) if label.language == "en"]
        status = ("multiple-reviewed" if len(known[cid]) > 1 else "reviewed" if known[cid] else
                  "ambiguous" if " (" in title or any(labels[alias] > 1 for alias in aliases) else
                  "unreviewed")
        kinds[f"{scheme}/{status}"].append(cid)
    return {key: sorted(ids, key=lambda cid: sha256(f"{salt}|{cid}".encode()).hexdigest())[:5]
            for key, ids in sorted(kinds.items())}


def measure(cases, known):
    counts = defaultdict(Counter)
    for case in cases:
        stratum = case["stratum"].split("/")[0]
        stats = counts[stratum]
        targets = known.get(case["concept"], set())
        candidates = [(w["source"], w["revision"], w["name"]) for w in case["candidates"]]
        stats["queries"] += 1
        stats["ranked"] += bool(candidates)
        stats["with_reviewed_target"] += bool(targets)
        for at in (1, 3, 8):
            stats[f"reviewed_target_at_{at}"] += bool(targets.intersection(candidates[:at]))
        case["reviewed_targets"] = [dict(zip(("source", "revision", "name"), row)) for row in sorted(targets)]
    return {stratum: dict(count) for stratum, count in sorted(counts.items())}


def run(corpus, baseline, hybrid, output, salt, prior):
    output.mkdir(parents=True, exist_ok=True)
    root = generation_path(corpus)
    excluded = {cid for profile in prior for concepts in read(profile)["cohort"].values() for cid in concepts}
    profile = output / "rc5-held-out-cohort.json"
    write(profile, {"salt": salt, "method": "Take the five lowest salted concept hashes in each stratum.",
                    "cohort": cohort(root, salt, excluded)})
    known = reviewed_targets(root)
    summary = {}
    for label, path in (("baseline", baseline), ("hybrid", hybrid)):
        heldout = sample(profile, [(corpus, path)], limit=8)
        summary[label] = measure(heldout["cases"], known)
        write(output / f"rc5-{label}-evidence.json", heldout)
    for path in prior:
        if path.stem.endswith("holdout"):
            diagnostic = sample(path, [(corpus, hybrid)], limit=8)
            summary["previous_holdout_retest"] = measure(diagnostic["cases"], known)
            write(output / "rc5-previous-holdout-retest.json", diagnostic)
    result = {"generation": root.name, "cohort": profile.name, "comparison": summary}
    write(output / "rc5-retrieval-comparison.json", result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("corpus", "baseline", "hybrid", "output"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--salt", required=True)
    parser.add_argument("--exclude", type=Path, action="append", default=[])
    args = parser.parse_args()
    print(json.dumps(run(args.corpus, args.baseline, args.hybrid, args.output, args.salt, args.exclude)))

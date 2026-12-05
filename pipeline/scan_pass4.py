"""Match a pinned, multilingual scientific lexicon against eligible private originals."""
import argparse
from collections import defaultdict, Counter
import hashlib
import json
from pathlib import Path
import re
import unicodedata
import zipfile

from pipeline.scan_pass3_corpus import ARCHIVES, PARADIS_SUBJECTS, REGISTRY_SHA, TOWER_HELD, W001_BATCHES, extract


def tokens(word):
    normalized = unicodedata.normalize("NFKD", word.casefold())
    return re.findall(r"[^\W_]+", "".join(c for c in normalized if not unicodedata.combining(c)))


def scan(archive, lexicon, private=None):
    prefixes = defaultdict(list)
    for key, labels in lexicon.items():
        for label in labels:
            words = tokens(label)
            if words and (len(words) > 1 or len(words[0]) >= 3):
                prefixes[words[0]].append((tuple(words), key))

    def hits(text):
        words = tokens(text)
        result = set()
        for i, word in enumerate(words):
            for form, key in prefixes.get(word, ()):
                if words[i:i + len(form)] == list(form):
                    result.add(key)
        return sorted(result)

    documents, failures = {}, Counter()

    def process(raw, member, expected=None):
        digest = hashlib.sha256(raw).hexdigest()
        if expected and digest != expected:
            raise ValueError(f"W001 checksum differs: {member}")
        if digest in documents:
            return
        try:
            terms = hits(extract(raw, Path(member).suffix.lower()))
        except (ValueError, RuntimeError, OSError, UnicodeError) as error:
            failures[type(error).__name__] += 1
            return
        documents[digest] = terms
        if private:
            private.write(json.dumps({"member": member, "sha256": digest, "candidates": terms}) + "\n")

    if archive.is_dir():
        with zipfile.ZipFile(archive / W001_BATCHES["batch-05"]) as bundle:
            registry = bundle.read("registry/combined-sources.jsonl")
        if hashlib.sha256(registry).hexdigest() != REGISTRY_SHA:
            raise ValueError("Unexpected W001 registry")
        records = [json.loads(row) for row in registry.splitlines()]
        for batch, name in W001_BATCHES.items():
            with zipfile.ZipFile(archive / name) as bundle:
                for record in records:
                    if (record.get("artifact_batch") != batch
                            or "hold" in record["permitted_processing_status"]):
                        continue
                    member = record["local_relative_file_path"]
                    process(bundle.read(member), member, record["sha256"])
    else:
        with archive.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != ARCHIVES[archive.name]:
                raise ValueError("Unexpected archive bytes")
        with zipfile.ZipFile(archive) as bundle:
            for member in sorted(bundle.namelist()):
                name = Path(member)
                if member.endswith("/") or TOWER_HELD.search(member):
                    continue
                history = name.name in {"curricula-knowledge.json", "curricula-knowledge.v2.json"}
                if not history and name.suffix.lower() not in {".pdf", ".xlsx", ".jsonld"}:
                    continue
                if archive.name.startswith("Paradis") and not PARADIS_SUBJECTS.search(member):
                    continue
                process(bundle.read(member), member)
    candidates = sorted({term for matches in documents.values() for term in matches})
    return {"documents": len(documents), "digests": sorted(documents), "candidates": candidates,
            "documents_with_matches": sum(bool(v) for v in documents.values()), "parse_failures": failures}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("lexicon", type=Path)
    parser.add_argument("private", type=Path)
    args = parser.parse_args()
    with args.private.open("w", encoding="utf-8") as output:
        report = scan(args.archive, json.loads(args.lexicon.read_text()), output)
    args.private.with_suffix(".summary.json").write_text(json.dumps(report, sort_keys=True) + "\n")
    print(f'{args.private.with_suffix(".summary.json")} {report["documents"]} documents, '
          f'{len(report["candidates"])} distinct matched candidates')


if __name__ == "__main__":
    main()

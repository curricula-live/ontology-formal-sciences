"""Generate private free-text vocabulary candidates from verified document structures."""
import argparse
from collections import Counter, defaultdict
from hashlib import file_digest, sha256
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import zipfile

from pipeline.scan_pass3_corpus import ARCHIVES, PARADIS_SUBJECTS, REGISTRY_SHA, TOWER_HELD, W001_BATCHES, extract

TITLES = {"h1", "h2", "h3", "h4", "h5", "dt", "glossterm"}
STOP = set("a an and are as at by for from in is it of on or that the to use was what when where which who with you și sau este din pentru".split())
WORD = re.compile(r"[^\W\d_][\w+-]*", re.UNICODE)
MATH = {"≤": "inequality", "≥": "inequality", "∈": "set membership", "∪": "set union",
        "∩": "set intersection", "√": "square root", "∑": "finite sum", "≈": "approximation",
        "⊥": "perpendicularity", "∥": "parallelism", "¬": "logical negation", "∧": "logical conjunction"}


class Headings(HTMLParser):
    def __init__(self):
        super().__init__()
        self.results = []
        self.pending = None
        self.buffer = []

    def handle_starttag(self, tag, attrs):
        if tag in TITLES:
            self.pending = tag
            self.buffer = []

    def handle_data(self, data):
        if self.pending:
            self.buffer.append(data)

    def handle_endtag(self, tag):
        if self.pending == tag:
            self.results.append(("glossary" if tag in {"dt", "glossterm"} else "heading", " ".join(self.buffer)))
            self.pending = None


def phrases(text, suffix, raw):
    if suffix in {".htm", ".html"}:
        html = Headings()
        html.feed(raw.decode("utf-8", errors="replace"))
        yield from html.results
    else:
        lines = text.splitlines()
        for i, line in enumerate(lines):
            line = line.strip()
            if not line:
                continue
            next_line = lines[i + 1].strip() if i + 1 < len(lines) else ""
            if len(next_line) > 2 and len(set(next_line)) == 1 and next_line[0] in "=-~^":
                yield "heading", line
            if line.startswith((".. glossary::", ".. index::")):
                yield "glossary", next_line
            if re.match(r"^(?:[-•*▪]|\d+\.\d+(?:\.\d+)?|\d+\.)\s", line):
                yield "topic-list", re.sub(r"^[^\s]+\s+", "", line)
            if suffix == ".pdf" and line[0].isupper() and not line.endswith((".", "!", "?")):
                yield "layout-short-line", line
    for term in re.findall(r"\*\*([^*\n]{4,70})\*\*|:term:`([^`\n]{4,70})`", text):
        yield "emphasised-term", term[0] or term[1]
    for symbol, term in MATH.items():
        if symbol in text:
            yield "mathematical-notation", term
    for block in re.findall(r"\b(?:define|explain|describe|compare|apply|understand)\s+([^.;:\n]{5,72})", text, flags=re.I):
        yield "learning-objective", block


def normalized(raw):
    raw = raw.strip()
    words = [x.casefold().strip("+-_") for x in WORD.findall(raw)]
    if not (1 <= len(words) <= 6 and 4 <= len(raw) <= 75 and words[0] not in STOP and words[-1] not in STOP):
        return None
    if sum(word not in STOP for word in words) < min(2, len(words)):
        return None
    if raw.endswith(("?", "!", ".")) or re.search(r"https?://|@|[\\/]", raw):
        return None
    return " ".join(words)


def original_members(archive):
    if archive.is_dir():
        with zipfile.ZipFile(archive / W001_BATCHES["batch-05"]) as bundle:
            registry = bundle.read("registry/combined-sources.jsonl")
        if sha256(registry).hexdigest() != REGISTRY_SHA:
            raise ValueError("Unexpected W001 registry")
        records = [json.loads(row) for row in registry.splitlines()]
        for batch, name in W001_BATCHES.items():
            with zipfile.ZipFile(archive / name) as bundle:
                for record in records:
                    if record.get("artifact_batch") == batch and "hold" not in record["permitted_processing_status"]:
                        member = record["local_relative_file_path"]
                        raw = bundle.read(member)
                        if sha256(raw).hexdigest() != record["sha256"]:
                            raise ValueError(f"W001 checksum differs: {member}")
                        yield member, raw
        return
    with archive.open("rb") as stream:
        if file_digest(stream, "sha256").hexdigest() != ARCHIVES[archive.name]:
            raise ValueError("Unexpected archive bytes")
    with zipfile.ZipFile(archive) as bundle:
        for member in sorted(bundle.namelist()):
            if member.endswith("/") or TOWER_HELD.search(member):
                continue
            name = Path(member)
            history = name.name in {"curricula-knowledge.json", "curricula-knowledge.v2.json"}
            if not history and name.suffix.lower() not in {".pdf", ".xlsx", ".jsonld"}:
                continue
            if archive.name.startswith("Paradis") and not PARADIS_SUBJECTS.search(member):
                continue
            yield member, bundle.read(member)


def discover(archive, private):
    term_docs, channels = defaultdict(set), defaultdict(set)
    seen, failures = set(), Counter()
    for member, raw in original_members(archive):
        digest = sha256(raw).hexdigest()
        if digest in seen:
            continue
        suffix = Path(member).suffix.lower()
        try:
            text = extract(raw, suffix)
        except (ValueError, RuntimeError, OSError, UnicodeError) as error:
            failures[type(error).__name__] += 1
            continue
        seen.add(digest)
        for channel, candidate in phrases(text, suffix, raw):
            if key := normalized(candidate):
                term_docs[key].add(digest)
                channels[key].add(channel)
    hits = {term for term, docs in term_docs.items() if len(docs) >= 2 or
            channels[term].intersection({"glossary", "mathematical-notation"})}
    for term in sorted(hits):
        print(json.dumps({"term": term, "sha256": sha256(term.encode()).hexdigest(),
                          "documents": sorted(term_docs[term]), "channels": sorted(channels[term])}), file=private)
    return {"documents": len(seen), "all_normalized_phrases": len(term_docs), "retained": len(hits),
            "by_channel": Counter(channel for term in hits for channel in channels[term]), "parse_failures": failures}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("private", type=Path)
    args = parser.parse_args()
    with args.private.open("w", encoding="utf-8") as stream:
        summary = discover(args.archive, stream)
    args.private.with_suffix(".summary.json").write_text(json.dumps(summary, sort_keys=True) + "\n")
    print(json.dumps(summary, sort_keys=True))


if __name__ == "__main__":
    main()

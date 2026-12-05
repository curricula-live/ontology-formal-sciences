"""Private, read-only vocabulary inventory for the pinned Tower and Paradis collections."""
import argparse
from collections import Counter
import hashlib
from html.parser import HTMLParser
import io
import json
from pathlib import Path
import re
import subprocess
from tempfile import NamedTemporaryFile
import xml.etree.ElementTree as ET
import zipfile

ARCHIVES = {
    "Tower-Ontology-Legacy-Sources.zip": "490c248f738b5f671be183814d08539806a86f88cc5107135d9a6f426bf56f8c",
    "Paradis-STEM-Curricula-Originals.zip": "5dd861ca84c8efc57ad345f2e739106f450edc11519e657e5bbe6626f116823a",
}
REGISTRY_SHA = "8cb5f728ccf937a80038a9950a4cc2123d3d0fb1d5098d7baf260f84d2b1f70e"
W001_BATCHES = {
    "batch-03": "W001-batch-03-bulk.zip",
    "batch-04": "W001-batch-04-private-cs-complete.zip",
    "batch-05": "W001-final-acquisition.zip",
}
TOWER_HELD = re.compile(r"teach computing|tcc curriculum|vocabulary_list|all-source-pdfs-merged", re.I)
PARADIS_SUBJECTS = re.compile(r"computer[_ -]?science|mathematic|informatics|informatica|digital[_ -]?(society|technology)|"
                              r"information[_ -]?(and[_ -]?)?communication[_ -]?technology|computing", re.I)
TERMS = re.compile(r"\b(?:array|binary search|binary numeral|coordinate|data type|digital circuit|function|graph|histogram|"
                   r"integer|iteration|linear equation|linked list|loop|memory|networks?|network protocol|normal form|"
                   r"operating system|parity|probability|queue|ratio|recursion|relational database|selection|"
                   r"stack|tree|variable|algorithm|authentication|encryption|machine learning|neural network|"
                   r"byte|boolean|subprogram|classe de complexité|lexical scope|indexed access|"
                   r"list[ăe]|tablou|tablouri|variabil[ăe]|funcți(?:e|i)|bucle|iterativ[ăe]?|"
                   r"grafuri|arbore|arbori|stiv[ăe]|sistem de operare|baz[ăe] de date|rețel[ăe])s?\b",
                   re.I)


class HtmlText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.skip = False
        self.text = []

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style"}:
            self.skip = True

    def handle_endtag(self, tag):
        if tag in {"script", "style"}:
            self.skip = False

    def handle_data(self, data):
        if not self.skip:
            self.text.append(data)


def extract(raw, suffix):
    if suffix == ".pdf":
        with NamedTemporaryFile(suffix=".pdf") as handle:
            handle.write(raw)
            handle.flush()
            return subprocess.check_output(["pdftotext", "-layout", handle.name, "-"],
                                           stderr=subprocess.DEVNULL).decode("utf-8")
    if suffix == ".xlsx":
        with zipfile.ZipFile(io.BytesIO(raw)) as workbook:
            return "\n".join(" ".join(ET.fromstring(workbook.read(item)).itertext())
                             for item in workbook.namelist()
                             if item == "xl/sharedStrings.xml" or
                             (item.startswith("xl/worksheets/sheet") and item.endswith(".xml")))
    text = raw.decode("utf-8")
    if suffix in {".htm", ".html"}:
        parser = HtmlText()
        parser.feed(text)
        return " ".join(parser.text)
    return text


def scan(path, candidates):
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if digest != ARCHIVES[path.name]:
        raise ValueError(f"Unknown bytes for {path.name}")
    counts = Counter()
    by_format = Counter()
    seen = set()
    frequency = Counter()
    with zipfile.ZipFile(path) as archive:
        for member in sorted(archive.namelist()):
            if member.endswith("/"):
                continue
            counts["members"] += 1
            if (path.name.startswith("Tower") and TOWER_HELD.search(member)
                    or "teach computing" in member.casefold()):
                counts["excluded_hold_or_mixed"] += 1
                continue
            suffix = Path(member).suffix.lower()
            extract_history = Path(member).name in {"curricula-knowledge.json", "curricula-knowledge.v2.json"}
            if not extract_history and suffix not in {".pdf", ".xlsx", ".jsonld"}:
                counts["metadata_or_unsupported"] += 1
                continue
            if path.name.startswith("Paradis") and not PARADIS_SUBJECTS.search(member):
                counts["other_subject_or_unclassified"] += 1
                continue
            raw = archive.read(member)
            member_digest = hashlib.sha256(raw).hexdigest()
            if member_digest in seen:
                counts["duplicate_bytes"] += 1
                continue
            seen.add(member_digest)
            try:
                contents = extract(raw, suffix)
            except (subprocess.CalledProcessError, UnicodeDecodeError, ET.ParseError, zipfile.BadZipFile):
                counts["parse_failure"] += 1
                continue
            counts["scanned"] += 1
            by_format[suffix] += 1
            terms = sorted({match.group().casefold() for match in TERMS.finditer(contents)})
            if terms:
                frequency.update(terms)
                counts["candidate_members"] += 1
            if candidates:
                candidates.write(json.dumps({"member": member, "sha256": member_digest,
                                             "terms": terms}, ensure_ascii=False) + "\n")
    return {"archive": path.name, "sha256": digest, "counts": dict(counts),
            "formats": dict(by_format), "terms": dict(frequency)}


def scan_w001(root, candidates):
    counts, formats, frequency = Counter(), Counter(), Counter()
    seen = {}
    paths = {batch: root / name for batch, name in W001_BATCHES.items()}
    with zipfile.ZipFile(paths["batch-05"]) as bundle:
        registry = bundle.read("registry/combined-sources.jsonl")
    if hashlib.sha256(registry).hexdigest() != REGISTRY_SHA:
        raise ValueError("Unexpected W001 registry")
    records = [json.loads(line) for line in registry.splitlines()]
    counts["registry_records"] = len(records)
    for batch, path in paths.items():
        with zipfile.ZipFile(path) as archive:
            for record in records:
                if record.get("artifact_batch") != batch:
                    continue
                if "hold" in record["permitted_processing_status"]:
                    counts["held"] += 1
                    continue
                source = record["source_id"]
                member = record["local_relative_file_path"]
                raw = archive.read(member)
                digest = hashlib.sha256(raw).hexdigest()
                if digest != record["sha256"]:
                    raise ValueError(f"W001 source digest mismatch: {source}")
                suffix = Path(member).suffix.lower()
                try:
                    if digest not in seen:
                        seen[digest] = sorted({m.group().casefold() for m in TERMS.finditer(extract(raw, suffix))})
                    terms = seen[digest]
                except (subprocess.CalledProcessError, UnicodeDecodeError, ET.ParseError, zipfile.BadZipFile):
                    counts["parse_failure"] += 1
                    continue
                counts[batch + "_scanned"] += 1
                formats[suffix] += 1
                if terms:
                    counts["candidate_records"] += 1
                    frequency.update(terms)
                if candidates:
                    candidates.write(json.dumps({"sourceId": source, "sha256": digest, "terms": terms},
                                                ensure_ascii=False) + "\n")
    counts["distinct_scanned_digests"] = len(seen)
    return {"registrySha256": REGISTRY_SHA, "counts": dict(counts),
            "formats": dict(formats), "terms": dict(frequency)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="Pinned archive or a directory containing W001 Batches 3–5")
    parser.add_argument("--private-output", type=Path)
    args = parser.parse_args()
    operation = scan_w001 if args.archive.is_dir() else scan
    if args.private_output:
        with args.private_output.open("w", encoding="utf-8") as candidates:
            data = operation(args.archive, candidates)
    else:
        data = operation(args.archive, None)
    print(json.dumps(data, sort_keys=True, ensure_ascii=False))


if __name__ == "__main__":
    main()

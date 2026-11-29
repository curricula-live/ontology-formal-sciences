"""Index pinned Formal Conjectures annotations as source metadata."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re

from pipeline.common import checksum, write
from pipeline.formal_library import git

REPOSITORY = "https://github.com/google-deepmind/formal-conjectures"
REVISION = "7efc6d1bc4e8a3ade51d63269ac108058fd6f3cc"
ATTRIBUTES = re.compile(
    r'^[ \t]*@\[(?P<attributes>(?:[^\[\]"]|"[^"\n]*")*?)\]\s*\n\s*'
    r'(?:(?:public|private|noncomputable|protected)\s+)*(?P<kind>theorem|lemma|def)\s+(?P<name>[^\s:{(]+)',
    re.M)
CATEGORY = re.compile(r'(?:^|,)\s*category (research (?:open|solved)|textbook|test|API)\b')
PROOF = re.compile(r'(?:^|,)\s*(conditional\s+)?formal_proof\b'
                   r'(?:\s+using\s+([\w-]+)\s+at\s+"([^"]+)")?')
AMS = re.compile(r'(?:^|,)\s*AMS ((?:\d+\s*)+)(?:,|$)')
LEXICAL = re.compile(r'"(?:[^"\\]|\\.)*"|--[^\n]*|/-', re.S)


def mask_comments(text):
    spans, cursor = [], 0
    while match := LEXICAL.search(text, cursor):
        cursor = match.end()
        if match[0].startswith('"'):
            continue
        if match[0] == "/-":
            depth = 1
            for boundary in re.finditer(r"/-|-/", text[cursor:]):
                depth += 1 if boundary[0] == "/-" else -1
                if not depth:
                    cursor += boundary.end()
                    break
            if depth:
                raise ValueError("Unclosed Lean block comment")
        spans.append((match.start(), cursor))
    parts, cursor = [], 0
    for start, end in spans:
        parts.extend([text[cursor:start], re.sub(r"[^\n]", " ", text[start:end])])
        cursor = end
    return "".join([*parts, text[cursor:]])


def index(checkout):
    if git(checkout, "rev-parse", "HEAD") != REVISION or git(
            checkout, "status", "--porcelain", "--untracked-files=no"):
        raise ValueError("Use the clean pinned Formal Conjectures checkout")
    files = [p for p in git(checkout, "ls-files", "--", "FormalConjectures").splitlines() if p.endswith(".lean")]
    rows = []
    for path in files:
        source = checkout / path
        text = source.read_text(encoding="utf-8")
        file_hash = checksum(source)
        for item in ATTRIBUTES.finditer(mask_comments(text)):
            attributes = item["attributes"]
            category = CATEGORY.search(attributes)
            if category is None:
                continue
            line = text.count("\n", 0, item.start("kind")) + 1
            ams = AMS.search(attributes)
            rows.append(dict(file=path, line=line, file_sha256=file_hash, name=item["name"], kind=item["kind"],
                             ams=ams[1].split() if ams else [], source_category=category[1],
                             source_proof_references=[dict(conditional=bool(c), system=s, location=u)
                                                      for c,s,u in PROOF.findall(attributes)],
                             verification_status="source-metadata-only",
                             url=f"{REPOSITORY}/blob/{REVISION}/{path}#L{line}"))
    return dict(revision=REVISION, toolchain=(checkout / "lean-toolchain").read_text().strip(),
                modules_scanned=len(files), annotations=dict(Counter(r["source_category"] for r in rows)),
                records=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    report = index(args.checkout)
    write(args.output, report)
    print(json.dumps({key: value for key, value in report.items() if key != "records"}))

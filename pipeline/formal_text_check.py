"""Compare Mathlib source header sightings with same-revision compiled observations."""
from collections import Counter, defaultdict
import argparse
import json
from pathlib import Path

from pipeline.common import ROOT, read
from pipeline.formal_library import discover, git
from pipeline.formal_partitions import batches, rows
from pipeline.parse.lean_index import headers


def compare(checkout, extraction):
    report = read(extraction)
    if report["source"] != "mathlib4" or report["revision"] != git(checkout, "rev-parse", "HEAD"):
        raise ValueError("Text and compiled inventories must be from the same Mathlib revision")
    if git(checkout, "status", "--porcelain", "--untracked-files=no"):
        raise ValueError("Mathlib checkout has tracked edits")
    by_module = defaultdict(list)
    processed = set()
    for raw, _ in batches(extraction, report):
        for row in rows(raw):
            if row["record_type"] == "module_inventory":
                processed.add(row["module"])
            elif row["record_type"] == "formal_declaration":
                name = row["name"]
                source_range = row["source_range"] or {}
                by_module[row["module"]].append(
                    (name, source_range.get("start_line"), row["is_generated_or_internal"], row["is_private"]))
    counts = Counter()
    samples = defaultdict(list)
    for module, relative in discover(checkout, ("Mathlib",), tracked=True).items():
        if report["modules"][module] != relative:
            raise ValueError(f"Mathlib file inventory differs at {module}")
        native = by_module[module]
        suffixes, locations = defaultdict(list), defaultdict(list)
        for name, line, _, _ in native:
            parts = name.split(".")
            for index in range(len(parts)):
                suffix = ".".join(parts[index:])
                suffixes[suffix].append(name)
                if line is not None:
                    locations[line, suffix].append(name)
        aligned = set()
        for header in headers(relative, (checkout / relative).read_text(encoding="utf-8-sig")):
            if header is None:
                counts["unfinished_header"] += 1
                continue
            counts["text_headers"] += 1
            token = header["token"]
            if module not in processed:
                counts["headers_in_unprocessed_modules"] += 1
                continue
            line = header["line"]
            exact = locations[line, token]
            candidates = suffixes[token]
            if len(exact) == 1:
                counts["module_line_and_token_matches"] += 1
                aligned.add(exact[0])
            elif len(candidates) == 1:
                counts["module_unique_token_only"] += 1
                aligned.add(candidates[0])
            else:
                category = "ambiguous_headers" if candidates else "unmatched_headers"
                counts[category] += 1
                if len(samples[category]) < 12:
                    samples[category].append({"module": module, "line": line, "token": token,
                                              "possibilities": candidates[:5]})
        for name, _, generated, private in native:
            counts["native_declarations"] += 1
            if name not in aligned:
                counts["native_without_matched_header"] += 1
                counts["unmatched_native_generated"] += generated
                counts["unmatched_native_private"] += private
    historical = read(ROOT / "sources/mathlib4/declaration-inventory.json")
    return {"revision": report["revision"], "modules_processed": len(processed),
            "historical_text_inventory": {k: historical[k] for k in ("revision", "modules", "records")},
            "counts": dict(counts), "header_examples": dict(samples)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    parser.add_argument("extraction", type=Path)
    args = parser.parse_args()
    print(json.dumps(compare(args.checkout, args.extraction), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

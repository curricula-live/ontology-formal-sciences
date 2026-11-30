"""Read a pinned native expansion profile and collect material for review."""
import argparse
from collections import defaultdict
from fnmatch import fnmatchcase
import json
from pathlib import Path

from pipeline.common import read, write
from pipeline.formal import SOURCES, digest_text
from pipeline.formal_conjecture_index import index
from pipeline.formal_library import LIBRARIES, discover
from pipeline.formal_partitions import batches, rows, verify_status

PROFILES = SOURCES.with_name("rc5-lean-profiles.json")


def modules(profile, checkout):
    spec = read(PROFILES)[profile]
    inventory = discover(checkout, LIBRARIES[spec["source"]], tracked=True)
    selection = set()
    for wanted in spec["modules"]:
        matches = {name for name in inventory if fnmatchcase(name, wanted)}
        if not matches:
            raise ValueError(f"Module selector has no match: {wanted}")
        selection.update(matches)
    return sorted(selection)


def evidence(checkout, marker):
    report = read(marker)
    annotations = defaultdict(list)
    if report["source"] == "formal-conjectures":
        for record in index(checkout)["records"]:
            annotations[record["file"], record["name"]].append(record)
    eligible = defaultdict(list)
    attached = []
    for path, _ in batches(marker, report):
        for row in rows(path):
            if row["record_type"] != "formal_declaration" or row["is_private"] or row["is_generated_or_internal"]:
                continue
            module, name, statement = row["module"], row["name"], row["elaborated_type"]
            result = {"module": module, "name": name, "kind": row["kind"], "statement": statement,
                      "fingerprint": digest_text(statement), "verification": verify_status(row),
                      "documentation": row["documentation"]}
            matches = annotations.get((report["modules"][module], name.rsplit(".", 1)[-1]), [])
            if len(matches) == 1 and row["source_range"]:
                result["source_annotation"] = matches[0]
                attached.append(result)
            if len(statement) <= 1150 and (result["documentation"] or row["is_structure"] or matches):
                eligible[module].append(result)
    def rank(row):
        return (not bool(row.get("source_annotation")), not bool(row["documentation"]),
                row["kind"] not in {"theorem", "definition", "inductive"}, row["name"])
    return {"source": report["source"], "revision": report["revision"], "source_annotations": attached,
            "review": [row for module in sorted(eligible) for row in sorted(eligible[module], key=rank)[:3]]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile")
    parser.add_argument("checkout", type=Path)
    parser.add_argument("--report", type=Path)
    parser.add_argument("--evidence", type=Path)
    opts = parser.parse_args()
    if opts.report:
        result = evidence(opts.checkout, opts.report)
        write(opts.evidence, result)
        print(json.dumps({"source": result["source"], "reviewable": len(result["review"]),
                          "annotated": len(result["source_annotations"])}))
    else:
        print("\n".join(modules(opts.profile, opts.checkout)))

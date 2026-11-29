"""Compare published source observations across revisions and extract scopes."""
import argparse
from collections import Counter
import gzip
import json
from pathlib import Path

from pipeline.common import checksum, read
from pipeline.formal import declaration_id, revision_id
from pipeline.formal_partitions import excluded_observation_iri, generation_path, module_iri


def checked(root, entry):
    path = root / entry["path"]
    if checksum(path) != entry["sha256"]:
        raise ValueError(f"Changed observation artifact: {path}")
    return path


def snapshot(corpus, source, revision=None):
    root = generation_path(corpus)
    manifest = read(root / "manifest.json")
    matches = [item for item in manifest["sources"] if item["source"] == source
               and (revision is None or revision == item["revision"])]
    if len(matches) != 1:
        raise ValueError(f"Choose a unique source revision for {source}")
    item = matches[0]
    return root, item, read(checked(root, item["module_inventory"]))


def declarations(root, source):
    for shard in source["partitions"]:
        with gzip.open(checked(root, shard["declarations"]), "rt", encoding="utf-8") as stream:
            yield from (json.loads(line) for line in stream)


def observe(corpus, source, name, revision=None):
    root, entry, modules = snapshot(corpus, source, revision)
    owner = source, entry["revision"]
    items = []
    for module, record in modules.items():
        for field, state in (("distinct_observations", "conflicting-excluded"),
                             ("duplicate_observations", "identical-repeated")):
            for row in record.get(field, []):
                if row["name"] == name:
                    iri = (excluded_observation_iri(owner, module, name) if field == "distinct_observations"
                           else revision_id(*owner, name))
                    items.append(dict(module=module, module_iri=str(module_iri(*owner, module)),
                                      state=state, iri=str(iri), **row))
    for row in declarations(root, entry):
        if row["name"] == name:
            items.append(dict(module=row["module"], module_iri=str(module_iri(*owner, row["module"])),
                              state="published", iri=row["revision_id"], body_fingerprint=row["body_fingerprint"],
                              statement_fingerprint=row["statement_fingerprint"]))
            break
    return dict(stable_id=declaration_id(source, name), observations=items)


def compare(previous, successor, source, older=None, newer=None):
    old_path, old_entry, old_modules = snapshot(previous, source, older)
    new_path, new_entry, new_modules = snapshot(successor, source, newer)
    fields = ("module", "statement_fingerprint", "body_fingerprint")
    def published(root, entry):
        return {r["name"]: tuple(r.get(f) for f in fields) for r in declarations(root, entry)}

    old, new = published(old_path, old_entry), published(new_path, new_entry)
    counts, changes = Counter(), []
    for name in sorted(old.keys() | new.keys()):
        a, b = old.get(name), new.get(name)
        if a == b:
            counts["unchanged"] += 1
            continue
        if a is None:
            status = old_modules.get(b[0], {}).get("status")
            states = ["added" if status in {None, "processed"} else "newly-observed"]
        elif b is None:
            status = new_modules.get(a[0], {}).get("status")
            states = ["removed" if status in {None, "processed"} else "unobserved"]
        else:
            states = [state for i, state in enumerate(("moved-module", "changed-statement", "changed-body"))
                      if a[i] != b[i]]
        counts.update(states)
        changes.append(dict(name=name, stable_id=declaration_id(source, name), change=states,
                            before=revision_id(source, old_entry["revision"], name) if a else None,
                            after=revision_id(source, new_entry["revision"], name) if b else None))
    return dict(source=source, previous_revision=old_entry["revision"], successor_revision=new_entry["revision"],
                counts=dict(counts), changes=changes)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    observations = commands.add_parser("observe")
    observations.add_argument("corpus", type=Path)
    observations.add_argument("source")
    observations.add_argument("name")
    observations.add_argument("--revision")
    diff = commands.add_parser("diff")
    diff.add_argument("before", type=Path)
    diff.add_argument("after", type=Path)
    diff.add_argument("source")
    diff.add_argument("--before-revision")
    diff.add_argument("--after-revision")
    args = parser.parse_args()
    print(json.dumps(observe(args.corpus, args.source, args.name, args.revision) if args.command == "observe"
                     else compare(args.before, args.after, args.source, args.before_revision, args.after_revision),
                     indent=2, ensure_ascii=False))

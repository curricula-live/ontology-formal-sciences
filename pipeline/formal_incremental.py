"""Combine verified extraction batches for the same immutable source inventories."""
import argparse
from collections import Counter
import os
from pathlib import Path
import shutil
import tempfile

from pipeline.common import checksum, read, write


def combine(base, delta, output, *, allow_context_growth=False):
    base_reports = {path.parent.name: path for path in base.glob("*/extraction.json")}
    delta_reports = {path.parent.name: path for path in delta.glob("*/extraction.json")}
    if not base_reports or not delta_reports or delta_reports.keys() - base_reports.keys():
        raise ValueError("Delta must contain a known source inventory")
    if output.exists():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    stats = {}
    with tempfile.TemporaryDirectory(dir=output.parent, prefix=".incremental-") as tmp:
        stage = Path(tmp) / "raw"
        for source, path in sorted(base_reports.items()):
            old = read(path)
            paths = [(path, old)]
            selected = set(old["selected"])
            combined = dict(old, batches=[])
            previous = set()
            origins = Counter()
            dest = stage / source
            dest.mkdir(parents=True)
            if source in delta_reports:
                new_path = delta_reports[source]
                new = read(new_path)
                for field in ("source", "revision", "toolchain", "eligible", "modules"):
                    if new[field] != old[field]:
                        raise ValueError(f"Delta changes {source} {field}")
                if not allow_context_growth and old["context"].keys() != new["context"].keys():
                    raise ValueError(f"Dependency context changed for {source}")
                context = {**old["context"], **new["context"]}
                for package in old["context"].keys() & new["context"].keys():
                    left, right = old["context"][package], new["context"][package]
                    if {k: v for k, v in left.items() if k != "modules"} != {
                        k: v for k, v in right.items() if k != "modules"
                    }:
                        raise ValueError(f"Dependency pin changed for {source}/{package}")
                    context[package] = dict(left, modules=sorted(set(left["modules"]) | set(right["modules"])))
                combined["context"] = context
                selected.update(new["selected"])
                paths.append((new_path, new))
            successful = [set(batch["modules"]) for _, run in paths for batch in run["batches"]
                          if batch["returncode"] == 0]
            planned = set().union(*successful)
            if sum(map(len, successful)) != len(planned) or not planned <= selected:
                raise ValueError(f"Overlapping or unselected successful batches for {source}")
            for report_path, report in paths:
                for batch in report["batches"]:
                    modules = set(batch["modules"])
                    if batch["returncode"]:
                        # Retain unresolved import failures; a successful retry replaces the old failure.
                        modules -= planned | previous
                        if not modules:
                            continue
                        previous.update(modules)
                        batch = dict(batch, modules=sorted(modules))
                    else:
                        raw_name = batch["raw"]
                        if Path(raw_name).name != raw_name:
                            raise ValueError(f"Invalid raw filename: {raw_name}")
                        origin = report_path.parent / raw_name
                        if checksum(origin) != batch["sha256"]:
                            raise ValueError(f"Changed raw batch: {origin}")
                        try:
                            os.link(origin, dest / raw_name)
                        except OSError:
                            shutil.copyfile(origin, dest / raw_name)
                        origins["delta" if report_path != path else "base"] += len(modules)
                    combined["batches"].append(batch)
            combined["selected"] = sorted(selected)
            compiled = set().union(*(set(run["selected"]) - set(run["missing_compiled_artifact"])
                                     for _, run in paths))
            combined["missing_compiled_artifact"] = sorted(selected - compiled)
            write(dest / "extraction.json", combined)
            stats[source] = dict(origins)
        stage.rename(output)
    return stats


if __name__ == "__main__":
    import json

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True, type=Path)
    parser.add_argument("--delta", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(combine(args.base, args.delta, args.output), sort_keys=True, indent=2))

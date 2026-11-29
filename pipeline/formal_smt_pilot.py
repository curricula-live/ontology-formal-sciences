"""Extract a dependency-ordered Lean-SMT profile with Lean 4.36.0."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile

from pipeline.common import checksum, read, write
from pipeline.formal import SOURCES
from pipeline.formal_library import EXTRACTOR, LIBRARIES, discover, git, run_native

SOURCE = "lean-smt"
MODULES = ("Smt.Reconstruct.Prop.Core", "Smt.Reconstruct.Util",
           "Smt.Reconstruct.Prop.Lemmas", "Smt.Reconstruct.Bool.Lemmas")
DEPENDENCY_ROOTS = {"auto": "Auto", "Qq": "Qq"}


def dependency_artifacts(checkout, dependencies):
    lock = {entry["name"]: entry["rev"] for entry in read(checkout / "lake-manifest.json")["packages"]}
    context, artifacts = {}, []
    for name, root in dependencies:
        if name not in lock or name not in DEPENDENCY_ROOTS or f"lake-{name.lower()}" in context:
            raise ValueError(f"Unexpected dependency selection {name}")
        root = Path(root).resolve()
        revision = git(root, "rev-parse", "HEAD")
        if revision != lock[name] or git(root, "status", "--porcelain", "--untracked-files=no"):
            raise ValueError(f"Use the clean locked dependency for {name}")
        directory = root / ".lake/build/lib/lean"
        modules = sorted(".".join(path.relative_to(directory).with_suffix("").parts)
                         for path in directory.rglob("*.olean"))
        if DEPENDENCY_ROOTS[name] not in modules:
            raise ValueError(f"Missing compiled root module for {name}")
        context[f"lake-{name.lower()}"] = {"revision": revision, "modules": modules}
        artifacts.append(directory)
    return context, artifacts


def extract(checkout, lean, output, existing_raw=None, selected=MODULES, dependencies=()):
    pins = read(SOURCES)["sources"]
    revision = pins[SOURCE]["revision"]
    if git(checkout, "rev-parse", "HEAD") != revision or git(
            checkout, "status", "--porcelain", "--untracked-files=no"):
        raise ValueError("Use a clean checkout of the pinned Lean-SMT revision")
    lean = lean.resolve()
    toolchain = subprocess.check_output([lean, "--version"], text=True).strip()
    if f"commit {pins['lean-core']['revision']}," not in toolchain:
        raise ValueError("Lean version disagrees with the registered toolchain")
    modules = discover(checkout, ("Smt",), tracked=True)
    if not selected or len(set(selected)) != len(selected) or not set(selected) <= modules.keys():
        raise ValueError("Lean-SMT reconstruction inventory changed")
    context = {key: {"revision": pins[key]["revision"], "modules": sorted(discover(
        lean.parent.parent / "src/lean", LIBRARIES[key], tracked=False))}
        for key in ("lean-core", "lean-std")}
    extras, artifacts = dependency_artifacts(checkout, dependencies) if dependencies else ({}, [])
    context.update(extras)
    context[SOURCE] = {"revision": revision, "modules": sorted(selected)}
    dest = output.resolve() / SOURCE
    dest.mkdir(parents=True, exist_ok=True)
    target = dest / "propositional-reconstruction.jsonl"
    with tempfile.TemporaryDirectory(dir=dest, prefix=".extract-") as temp:
        stage = Path(temp)
        candidate = stage / "batch.jsonl"
        if existing_raw:
            import shutil
            shutil.copyfile(existing_raw, candidate)
            timing = {"returncode": 0}
        else:
            env = {**os.environ, "LEAN_PATH": os.pathsep.join(map(str, [stage, *artifacts])),
                   "LEAN_NUM_THREADS": "1"}
            for name in selected:
                original = checkout / modules[name]
                compiled = stage / Path(*name.split(".")).with_suffix(".olean")
                compiled.parent.mkdir(parents=True, exist_ok=True)
                subprocess.run([lean, "-o", compiled, original], cwd=checkout, env=env, check=True)
            subprocess.run([lean, "-o", stage / "FormalExtract.olean", EXTRACTOR],
                           cwd=EXTRACTOR.parents[2], env=env, check=True)
            inventory = stage / "modules.txt"
            inventory.write_text("\n".join(selected) + "\n", encoding="utf-8")
            driver = stage / "Run.lean"
            operands = " ".join(json.dumps(str(x)) for x in (SOURCE, revision, inventory, candidate))
            driver.write_text("import FormalExtract\n" + "".join(f"import {m}\n" for m in selected)
                              + "set_option maxHeartbeats 0\n" + f"#formal_library {operands}\n",
                              encoding="utf-8")
            timing = run_native([lean, driver], env, dest / "extract.log", cwd=stage)
            if timing["returncode"]:
                raise RuntimeError(f"Lean-SMT extraction failed. See {dest / 'extract.log'}")
        observations = set()
        with candidate.open(encoding="utf-8") as stream:
            for line in stream:
                row = json.loads(line)
                if row["record_type"] == "environment_owner":
                    continue
                if (row["source"], row["revision"]) != (SOURCE, revision) or row["module"] not in selected:
                    raise ValueError("Lean-SMT observation outside the pinned pilot")
                if row["record_type"] == "module_inventory":
                    observations.add(row["module"])
        if observations != set(selected):
            raise ValueError("Lean-SMT extraction module inventory is incomplete")
        candidate.replace(target)
    report = {"source": SOURCE, "revision": revision, "toolchain": toolchain, "context": context,
              "eligible": sorted(modules), "modules": modules, "selected": sorted(selected),
              "missing_compiled_artifact": [],
              "batches": [{"modules": sorted(selected), "raw": target.name, "sha256": checksum(target),
                           "raw_bytes": target.stat().st_size, **timing}]}
    write(dest / "extraction.json", report)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    parser.add_argument("lean", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--existing-raw", type=Path)
    parser.add_argument("--profile", type=Path, help="JSON list of modules in dependency order")
    parser.add_argument("--dependency", action="append", nargs=2, default=[], metavar=("NAME", "CHECKOUT"),
                        help="Compiled dependency checkout matching Lean-SMT's lockfile")
    opts = parser.parse_args()
    extract(opts.checkout, opts.lean, opts.output, opts.existing_raw,
            read(opts.profile) if opts.profile else MODULES, opts.dependency)

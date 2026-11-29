"""Extract a revision-pinned Lean library, then build and verify formal partitions."""
from __future__ import annotations

import argparse
from collections import deque
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time

from pipeline.common import ROOT, checksum, read, write
from pipeline.formal import SOURCES

LIBRARIES = {
    "lean-core": ("Init", "Lean"),
    "lean-std": ("Std",),
    "mathlib4": ("Mathlib",),
    "cslib": ("Cslib",),
    "batteries": ("Batteries",),
    "formal-conjectures": ("FormalConjectures", "FormalConjecturesForMathlib", "FormalConjecturesUtil"),
    "lean-smt": ("Smt",),
    "tcslib": ("TCSlib",),
}
EXTRACTOR = ROOT / "pipeline/lean/FormalExtract.lean"
MODULE_COMPONENT = re.compile(r"[A-Za-z_][A-Za-z_0-9']*")
QUOTED_COMPONENT = re.compile(r"[A-Za-z_0-9][A-Za-z_0-9.]*")


def git(directory: Path, *args: str) -> str:
    return subprocess.check_output(["git", "-C", directory, *args], text=True).strip()


def module_name(path: Path) -> str:
    components = []
    for part in path.with_suffix("").parts:
        if MODULE_COMPONENT.fullmatch(part):
            components.append(part)
        elif QUOTED_COMPONENT.fullmatch(part):
            components.append(f"«{part}»")
        else:
            raise ValueError(f"Unsupported Lean module path: {path}")
    return ".".join(components)


def discover(directory: Path, roots: tuple[str, ...], *, tracked: bool) -> dict[str, str]:
    """Use release source files or the checkout's tracked library files."""
    if tracked:
        paths = git(directory, "ls-files", "-z", "--", *roots, *(r + ".lean" for r in roots)).split("\0")
    else:
        paths = [str(p.relative_to(directory)) for root in roots
                 for p in (directory / root).rglob("*.lean")]
        paths.extend(root + ".lean" for root in roots)
    modules = {}
    for path in sorted(set(paths)):
        if not path.endswith(".lean"):
            continue
        module = module_name(Path(path))
        modules[module] = path
    if not modules:
        raise ValueError(f"No module sources in {directory} for {roots}")
    return modules


def package_context(lake_dir: Path, env: dict) -> tuple[list[Path], dict[str, dict]]:
    """Resolve Lake's artifact path and record the exact checked-out packages."""
    manifest = read(lake_dir / "lake-manifest.json")
    path = subprocess.check_output(["lake", "env", "printenv", "LEAN_PATH"],
                                   cwd=lake_dir, env=env, text=True).strip()
    package_root = lake_dir / manifest["packagesDir"]
    search = [Path(p).resolve() for p in path.split(os.pathsep) if p]
    packages = {manifest["name"]: (lake_dir, git(lake_dir, "rev-parse", "HEAD"))}
    for package in manifest["packages"]:
        directory = package_root / package["name"].strip("«»")
        if not directory.is_dir() and (directory / ".lake/build/lib/lean").resolve() not in search:
            continue
        actual = git(directory, "rev-parse", "HEAD")
        if actual != package["rev"]:
            raise ValueError(f"Lake dependency {package['name']} does not match its lock")
        packages[package["name"]] = directory, actual
    revisions = {}
    registered = {"mathlib": "mathlib4", "cslib": "cslib", "batteries": "batteries", "smt": "lean-smt",
                  "tcslib": "tcslib", "formal_conjectures": "formal-conjectures"}
    for name, (directory, revision) in packages.items():
        if git(directory, "status", "--porcelain", "--untracked-files=no"):
            raise ValueError(f"Dirty Lake package: {name}")
        source = registered.get(name.strip("«»").lower(), "lake-" + name.lower())
        artifact_dir = directory / ".lake/build/lib/lean"
        modules = sorted(module_name(file.relative_to(artifact_dir))
                         for file in artifact_dir.rglob("*.olean"))
        revisions[source] = {"revision": revision, "modules": modules}
    return search, revisions


def atomic_write(path: Path, payload: dict) -> None:
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        temp = Path(stream.name)
    try:
        write(temp, payload)
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def run_native(command: list, env: dict, log: Path, *, cwd=None) -> dict:
    start = time.monotonic()
    with log.open("wb") as output, subprocess.Popen(
            command, env=env, cwd=cwd, stdout=output, stderr=subprocess.STDOUT) as child:
        _, status, usage = os.wait4(child.pid, 0)
        child.returncode = os.waitstatus_to_exitcode(status)
    return {"seconds": round(time.monotonic() - start, 3),
            "peak_rss_kib": usage.ru_maxrss, "returncode": child.returncode}


def compatible_extractor(scratch, version):
    if version != "4.25.0":
        return EXTRACTOR
    text = EXTRACTOR.read_text(encoding="utf-8")
    package = "let package? := env.getModulePackageByIdx? moduleIdx"
    if package not in text:
        raise ValueError("Lean 4.25 extractor package compatibility no longer applies")
    driver = scratch / "FormalExtract.lean"
    driver.write_text(text.replace("import Lean.Compiler.ModPkgExt\n", "").replace(
        package, "let package? : Option String := none"), encoding="utf-8")
    return driver


def batch_groups(args, revision, selected, ready):
    if args.plan is None:
        size = args.batch_size or max(len(ready), 1)
        return [ready[i:i + size] for i in range(0, len(ready), size)]
    profile = read(args.plan)["sources"][args.source]
    groups = [entry["modules"] for entry in profile["batches"] if entry["returncode"] == 0]
    listed = [module for group in groups for module in group]
    if (profile["revision"] != revision or profile["eligible_modules"] != len(selected)
            or len(listed) != len(set(listed)) or set(listed) != set(ready) or set(ready) != set(selected)):
        raise ValueError(f"Compiled inventory differs from the extraction plan for {args.source}")
    return groups


def extract(args) -> dict:
    registry = read(SOURCES)["sources"]
    pin = registry[args.source]
    revision = args.revision or pin["revision"]
    if revision not in {pin["revision"], pin.get("historical_evidence_revision")}:
        raise ValueError(f"Revision is not registered for {args.source}: {revision}")
    lean = args.lean.resolve(strict=True)
    plugins = [path.resolve(strict=True) for path in args.lean_plugin]
    plugin_pins = [checksum(path) for path in plugins]
    plugin_options = [f"--plugin={path}" for path in plugins]
    env = {**os.environ, "PATH": str(lean.parent) + os.pathsep + os.environ["PATH"]}
    for name in ("LEAN_PATH", "GH_TOKEN", "GITHUB_TOKEN"):
        env.pop(name, None)
    lean_pin = pin.get("toolchain_commit", registry["lean-core"]["revision"])
    lean_version = pin.get("toolchain_version", "4.36.0")
    version = subprocess.check_output([lean, "--version"], env=env, text=True).strip()
    if f"commit {lean_pin}," not in version:
        raise ValueError(f"Lean executable does not match profile: {version}")
    bundled = args.source in {"lean-core", "lean-std"}
    sysroot = lean.parent.parent
    if bundled:
        directory = sysroot / "src/lean"
        search, context = [], {}
        own_artifacts = sysroot / "lib/lean"
    else:
        if not args.checkout:
            raise ValueError("A pinned --checkout is required for a Lake package")
        directory = args.checkout.resolve(strict=True)
        if git(directory, "rev-parse", "HEAD") != revision:
            raise ValueError(f"Checkout does not match revision for {args.source}")
        if (directory / "lean-toolchain").read_text().strip() != f"leanprover/lean4:v{lean_version}":
            raise ValueError("Library lean-toolchain does not match the profile")
        search, context = package_context((args.lake_workspace or directory).resolve(), env)
        own_artifacts = directory / ".lake/build/lib/lean"
        if own_artifacts not in search:
            raise ValueError("Lake workspace does not select the requested checkout")
    for source in ("lean-core", "lean-std"):
        context[source] = {"revision": lean_pin,
                           "modules": sorted(discover(sysroot / "src/lean", LIBRARIES[source], tracked=False))}
    modules = discover(directory, LIBRARIES[args.source], tracked=not bundled)
    if args.module:
        unknown = set(args.module) - modules.keys()
        if unknown:
            raise ValueError(f"Unknown owned modules: {sorted(unknown)}")
    selected = sorted(set(args.module or modules))
    absent, ready = [], []
    for module in selected:
        relative = Path(modules[module]).with_suffix(".olean")
        artifact = next((p / relative for p in [*search, sysroot / "lib/lean"]
                         if (p / relative).is_file()), None)
        if artifact is None:
            absent.append(module)
        elif artifact != own_artifacts / relative:
            raise ValueError(f"Unexpected artifact owner for {module}: {artifact}")
        else:
            ready.append(module)
    if absent and not args.available:
        raise ValueError(f"{len(absent)} modules lack .olean files: {absent[:8]}. "
                         "Use --available to publish an explicitly incomplete inventory.")
    dest = args.output.resolve() / args.source
    dest.mkdir(parents=True, exist_ok=True)
    groups = batch_groups(args, revision, selected, ready)
    report = {"source": args.source, "revision": revision, "toolchain": version,
              "modules": modules, "eligible": sorted(modules), "selected": selected,
              "missing_compiled_artifact": absent, "context": context, "batches": []}
    with (dest / ".extract.lock").open("w") as lock, tempfile.TemporaryDirectory(prefix="formal-lean-") as scratch:
        fcntl.flock(lock, fcntl.LOCK_EX)
        snapshots = None
        if args.checkpoint_repository:
            from pipeline.formal_raw_checkpoint import RawSnapshots
            from pipeline.formal_offsite import DraftStore

            snapshots = RawSnapshots(DraftStore(args.checkpoint_repository, args.checkpoint_commit), dest, args.source)
        scratch = Path(scratch)
        env["LEAN_PATH"] = os.pathsep.join(map(str, [scratch, *search]))
        extractor = compatible_extractor(scratch, lean_version)
        subprocess.run([lean, "-DwarningAsError=true", "-o", scratch / "FormalExtract.olean",
                        extractor], env=env, cwd=scratch if extractor != EXTRACTOR else None,
                       check=True, timeout=180)
        pending = deque(groups)
        while pending:
            group = pending.popleft()
            plan = [args.source, revision, version, checksum(extractor), group, context]
            if plugin_pins:
                plan.append(plugin_pins)
            key = hashlib.sha256(json.dumps(plan, sort_keys=True).encode()).hexdigest()
            raw = dest / (key + ".jsonl")
            mark = dest / (key + ".json")
            restored = False
            if snapshots and not (mark.is_file() and raw.is_file()):
                restored = snapshots.restore(key)
            previous = read(mark) if mark.is_file() else {}
            if raw.is_file() and previous.get("modules") == group and previous.get("sha256") == checksum(raw):
                report["batches"].append(previous)
                atomic_write(dest / "extraction.json", report)
                if snapshots and not restored:
                    snapshots.save(key)
                continue
            inventory = scratch / "modules.txt"
            inventory.write_text("\n".join(group) + "\n", encoding="utf-8")
            driver = scratch / "Library.lean"
            staged = dest / (key + ".partial")
            operands = " ".join(json.dumps(str(v), ensure_ascii=False)
                                for v in (args.source, revision, inventory, staged))
            driver.write_text("import FormalExtract\n"
                              + "".join(f"import {module}\n" for module in group)
                              + "set_option maxHeartbeats 0\n"
                              + "set_option maxRecDepth 4096\n"
                              + f"#formal_library {operands}\n", encoding="utf-8")
            stats = run_native([lean, *plugin_options, driver], env, dest / (key + ".log"))
            batch = {"modules": group, **stats, "log": key + ".log"}
            if stats["returncode"] == 0:
                staged.replace(raw)
                batch.update(raw=raw.name, sha256=checksum(raw), raw_bytes=raw.stat().st_size)
                atomic_write(mark, batch)
            else:
                staged.unlink(missing_ok=True)
                if args.split_failed and len(group) > 1:
                    middle = len(group) // 2
                    pending.appendleft(group[middle:])
                    pending.appendleft(group[:middle])
                    continue
            report["batches"].append(batch)
            atomic_write(dest / "extraction.json", report)
            if snapshots and stats["returncode"] == 0:
                snapshots.save(key)
        atomic_write(dest / "extraction.json", report)
    return {key: report[key] for key in ("source", "revision", "toolchain")} | {
        "modules_discovered": len(modules), "modules_selected": len(selected),
        "modules_missing_compiled_artifact": len(absent),
        "batches": [{"module_count": len(batch["modules"]), **{k: v for k, v in batch.items()
                                                              if k != "modules"}}
                    for batch in report["batches"]],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    native = commands.add_parser("extract")
    native.add_argument("--source", choices=LIBRARIES, required=True)
    native.add_argument("--revision")
    native.add_argument("--lean", type=Path, required=True)
    native.add_argument("--checkout", type=Path)
    native.add_argument("--lake-workspace", type=Path)
    native.add_argument("--output", type=Path, required=True)
    native.add_argument("--module", action="append")
    native.add_argument("--lean-plugin", action="append", default=[], type=Path,
                        help="Load a pinned native Lean plugin for this extraction")
    native.add_argument("--batch-size", type=int, default=0)
    native.add_argument("--plan", type=Path, help="Replay the batch boundaries of a complete native input inventory")
    native.add_argument("--checkpoint-repository")
    native.add_argument("--checkpoint-commit")
    native.add_argument("--available", action="store_true")
    native.add_argument("--split-failed", action="store_true",
                        help="Retry a failed multi-module import as smaller batches")
    build_parser = commands.add_parser("build")
    build_parser.add_argument("--raw", type=Path, action="append", required=True)
    build_parser.add_argument("--output", type=Path, required=True)
    build_parser.add_argument("--require-complete", action="store_true")
    build_parser.add_argument("--rebuild", action="store_true")
    verify = commands.add_parser("check")
    verify.add_argument("corpus", type=Path)
    verify.add_argument("--checksums-only", action="store_true")
    search = commands.add_parser("search")
    search.add_argument("corpus", type=Path)
    filters = search.add_mutually_exclusive_group(required=True)
    filters.add_argument("--concept")
    filters.add_argument("--declaration")
    filters.add_argument("--terms")
    search.add_argument("--limit", type=int, default=20)
    args = parser.parse_args()
    if args.command == "extract":
        if args.batch_size < 0:
            parser.error("batch size must be nonnegative")
        if args.plan and (args.module or args.batch_size or args.available or args.split_failed):
            parser.error("--plan requires a complete inventory and supplies its own batch boundaries")
        if bool(args.checkpoint_repository) != bool(args.checkpoint_commit):
            parser.error("Supply both checkpoint repository and commit")
        result = extract(args)
    else:
        from pipeline import formal_partitions
        if args.command == "build":
            result = formal_partitions.build(args.raw, args.output, require_complete=args.require_complete,
                                             rebuild=args.rebuild)
        elif args.command == "check":
            result = formal_partitions.check(args.corpus, parse_rdf=not args.checksums_only)
        else:
            result = formal_partitions.search(args)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

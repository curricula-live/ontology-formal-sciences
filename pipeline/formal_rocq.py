"""Extract declarations from the pinned Rocq compiler's global references and proof environment."""
import argparse
from collections import defaultdict
from hashlib import md5, sha256
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

from pipeline.common import checksum, read
from pipeline.formal import SOURCES
from pipeline.formal_library import atomic_write, git
from pipeline.formal_offsite import DraftStore
from pipeline.formal_partitions import encoded
from pipeline.formal_raw_checkpoint import RawSnapshots

SOURCE = "rocq-undecidability"
NAMESPACE = "Undecidability"
KINDS = {"def": "definition", "abbrev": "abbreviation", "prf": "theorem",
         "ind": "inductive", "constr": "constructor", "rec": "inductive",
         "proj": "definition", "ax": "axiom", "axiom": "axiom", "cl": "inductive"}
IDENTIFIER = re.compile(r"[^\W\d][\w']*(?:\.[^\W\d][\w']*)*")
ASSUMPTION = re.compile(r"^([\w'.]+)\s*:", re.M)
OPAM_HOME = "/home/rocq"


def qualified(*components):
    name = ".".join(value for value in components if value != "<>")
    return name if IDENTIFIER.fullmatch(name) else None


def native_globals(path, module):
    source = path.read_bytes()
    header, owner, *observations = path.with_suffix(".glob").read_text(encoding="utf-8").splitlines()
    if (header, owner) != (f"DIGEST {md5(source, usedforsecurity=False).hexdigest()}", "F" + module):
        raise ValueError(f"Rocq export does not match its pinned source: {path}")
    declarations, imports = {}, set()
    for observation in observations:
        parts = observation.split()
        if len(parts) == 5 and parts[0].startswith("R") and parts[-1] == "lib":
            if qualified(parts[1]):
                imports.add(parts[1])
        elif len(parts) == 4 and parts[0] in KINDS:
            kind, offsets, scope, label = parts
            name = qualified(module, scope, label)
            if name:
                start = int(offsets.split(":", 1)[0])
                declarations.setdefault(name, (KINDS[kind], source.count(b"\n", 0, start) + 1))
    return declarations, sorted(imports)


def native_probe(checkout, image, modules, declarations):
    """Query the native environment and retry rejected groups to account for inaccessible locals."""
    records = []
    with tempfile.TemporaryDirectory(dir=checkout, prefix=".rocq-export-") as tmp:
        stage = Path(tmp)
        names = sorted(declarations)
        def ask(group):
            commands = [*(f"Require {module}." for module in modules), "Set Printing Width 120."]
            outputs = {}
            for number, name in enumerate(group):
                prefix = f"/project/{stage.name}/{number}"
                commands.append(f'Redirect "{prefix}-type" Check @{name}.')
                if declarations[name][0] in {"theorem", "axiom"}:
                    commands.append(f'Redirect "{prefix}-assumptions" Print Assumptions {name}.')
                outputs[name] = number
            for path in stage.glob("*.out"):
                path.unlink()
            driver = stage / "Probe.v"
            driver.write_text("\n".join(commands) + "\n", encoding="utf-8")
            args = ["docker", "run", "--rm", "--network", "none", "--pull", "never", "--user",
                    f"{os.getuid()}:{os.getgid()}", "--env", f"HOME={OPAM_HOME}",
                    "-v", f"{checkout}:/project", "-w", "/project", image,
                    "/bin/bash", "-c", 'cd theories && exec rocq repl -batch -quiet -Q . Undecidability -l "$1"',
                    "rocq-export", f"/project/{stage.name}/Probe.v"]
            result = subprocess.run(args, capture_output=True, text=True, timeout=150)
            if result.returncode:
                if "Opam has not been initialised" in result.stderr:
                    raise RuntimeError(result.stderr.strip())
                if len(group) > 1:
                    halfway = len(group) // 2
                    ask(group[:halfway])
                    ask(group[halfway:])
                else:
                    records.append(dict(record_type="declaration_failure", name=group[0], module=declarations[group[0]][2],
                                        error=(result.stderr or result.stdout)[-1600:]))
                return
            for name, number in outputs.items():
                native = (stage / f"{number}-type.out").read_text(encoding="utf-8").strip()
                _, delimiter, statement = native.partition(":")
                if not delimiter or not statement.strip():
                    raise ValueError(f"Missing native type for {name}")
                assumption_file = stage / f"{number}-assumptions.out"
                assumptions = assumption_file.read_text(encoding="utf-8").strip() if assumption_file.exists() else None
                if declarations[name][0] in {"theorem", "axiom"} and not assumptions:
                    raise ValueError(f"Missing native assumption report for {name}")
                if assumptions is not None and "Closed under the global context" not in assumptions and not assumptions.startswith("Axioms:"):
                    raise ValueError(f"Unsupported Rocq assumption report for {name}: {assumptions}")
                kind, line, module = declarations[name]
                axioms = sorted(set(ASSUMPTION.findall(assumptions or "")) - {"Axioms"})
                if assumptions and assumptions.startswith("Axioms:") and not axioms:
                    raise ValueError(f"Rocq assumption names could not be read for {name}")
                own_assumption = kind == "theorem" and any(
                    name == axiom or name.endswith("." + axiom) for axiom in axioms)
                records.append(dict(record_type="formal_declaration", name=name, module=module, kind=kind, formal_system="Rocq",
                                    elaborated_type=statement.strip(), documentation=None, source_range={"start_line": line},
                                    rocq_assumptions=assumptions, type_dependencies=[], value_dependencies=[], transitive_axioms=axioms,
                                    related_declarations=[], structure_fields=[], structure_parents=[], is_private=False,
                                    is_generated_or_internal=False, is_structure=False, is_type_class=False, explicit_axiom=kind == "axiom",
                                    direct_admission=own_assumption, opaque=False, body_available=False, body_hash64=None))
        if names:
            ask(names)
    return records


def extract(checkout, output, prefixes, repository=None, commit=None, *, batch_size=16):
    pin = read(SOURCES)["sources"][SOURCE]
    revision = git(checkout, "rev-parse", "HEAD")
    if revision != pin["revision"] or git(checkout, "status", "--porcelain", "--untracked-files=no"):
        raise ValueError("Use a clean checkout of the pinned Rocq library")
    if checksum(checkout / "LICENSE") != checksum(SOURCES.with_name("rocq-undecidability-MPL-2.0.txt")):
        raise ValueError("Rocq library license differs from the reviewed copy")
    modules = {}
    for entry in git(checkout, "ls-files", "--", "theories").splitlines():
        if entry.endswith(".v"):
            module = qualified(NAMESPACE, *Path(entry).relative_to("theories").with_suffix("").parts)
            if module is None:
                raise ValueError(f"Invalid Rocq module path: {entry}")
            modules[module] = entry
    selected = [name for name in sorted(modules) if not prefixes or name.startswith(tuple(prefixes))]
    if not selected:
        raise ValueError("Rocq module profile is empty")
    available = [name for name in selected if all((checkout / modules[name]).with_suffix(ext).is_file()
                                                 for ext in (".vo", ".glob"))]
    dest = output / SOURCE
    dest.mkdir(parents=True, exist_ok=True)
    snapshots = RawSnapshots(DraftStore(repository, commit), dest, SOURCE) if repository else None
    record = {"source": SOURCE, "revision": revision, "toolchain": pin["checker"], "modules": modules,
              "eligible": sorted(modules), "selected": selected,
              "missing_compiled_artifact": sorted(set(selected).difference(available)),
              "context": {SOURCE: {"revision": revision, "modules": sorted(modules)}}, "batches": []}
    for offset in range(0, len(available), batch_size):
        group = available[offset:offset + batch_size]
        plan = [revision, pin["image"], checksum(Path(__file__)),
                *[[module, *(checksum((checkout / modules[module]).with_suffix(ext))
                             for ext in (".v", ".vo", ".glob"))] for module in group]]
        key = sha256(encoded(plan).encode()).hexdigest()
        marker, raw = dest / (key + ".json"), dest / (key + ".jsonl")
        if snapshots and not marker.exists():
            snapshots.restore(key)
        if not marker.exists() or not raw.exists() or read(marker)["sha256"] != checksum(raw):
            declarations, inventories = {}, []
            for module in group:
                native, imports = native_globals(checkout / modules[module], module)
                declarations.update({name: (*item, module) for name, item in native.items()})
                inventories.append(dict(record_type="module_inventory", module=module, discovered=len(native),
                                        imports=imports, shadowed_module_entries=0))
            module_rows = defaultdict(list)
            for row in native_probe(checkout, pin["image"], group, declarations):
                module_rows[row["module"]].append(row)
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=dest, delete=False) as stream:
                for inventory in inventories:
                    for row in [inventory, *module_rows[inventory["module"]]]:
                        stream.write(encoded(dict(source=SOURCE, revision=revision, **row)) + "\n")
            Path(stream.name).replace(raw)
            atomic_write(marker, {"modules": group, "returncode": 0, "raw": raw.name,
                                  "raw_bytes": raw.stat().st_size, "sha256": checksum(raw)})
            if snapshots:
                snapshots.save(key)
        record["batches"].append(read(marker))
        atomic_write(dest / "extraction.json", record)
    return record


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--prefix", action="append", default=[])
    parser.add_argument("--repository")
    parser.add_argument("--commit")
    parser.add_argument("--batch-size", type=int, default=16)
    args = parser.parse_args()
    if bool(args.repository) != bool(args.commit):
        parser.error("Supply both the GitHub repository and commit to checkpoint")
    if args.batch_size < 1:
        parser.error("Batch size must be positive")
    result = extract(args.checkout.resolve(), args.output, args.prefix, args.repository, args.commit,
                     batch_size=args.batch_size)
    print(json.dumps({key: len(result[key]) for key in ("eligible", "selected", "batches", "missing_compiled_artifact")}))

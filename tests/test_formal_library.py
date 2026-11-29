import gzip
from types import SimpleNamespace

import pytest

from pipeline.common import ROOT, checksum, read, write
from pipeline.formal_partitions import build, check, encoded, resolver, search, verify_status


def test_compiled_verification_distinguishes_admissions_and_axioms():
    info = {"kind": "theorem", "explicit_axiom": False, "direct_admission": False,
            "transitive_axioms": ["Classical.choice"], "body_available": True}
    assert verify_status(info) == "compiled-theorem-with-body"
    assert verify_status(info | {"transitive_axioms": ["sorryAx"]}) == "transitive-admitted-dependency"
    assert verify_status(info | {"direct_admission": True}) == "direct-admitted-dependency"
    assert verify_status(info | {"kind": "axiom", "explicit_axiom": True}) == "explicit-axiom"
    assert verify_status(info | {"body_available": False}) == "compiled-theorem-body-unavailable"


def test_resolution_prefers_origin_module_and_revision():
    old = ("mathlib4", "old")
    new = ("mathlib4", "new")
    std = ("lean-std", "toolchain")
    context = {"Mathlib.Data": old, "Std.Sat": std}
    published = {old: {"M.old": "Mathlib.Data"}, new: {"M.shared": "Mathlib.Data"},
                 std: {"S.check": "Std.Sat"}}
    lookup = resolver(new, context,
                      {"M.shared": "Mathlib.Data", "S.check": "Std.Sat", "X": "Other"},
                      {"Mathlib.Data"}, published[new], published)
    assert lookup("M.shared")[1] == "outside-publication-scope"
    assert "/old/" in str(lookup("M.shared")[0])
    assert lookup("S.check")[1] == "imported"
    assert lookup("X")[1] == "environment-only"
    assert lookup("missing")[1] == "unresolved-in-environment"


def materialize_gcd(tmp_path):
    from pipeline.formal_partitions import rows

    origin = ROOT / "formal/pilot/declarations.jsonl"
    record = next(row for row in rows(origin) if row["name"] == "Nat.gcd")
    source, rev, module = record["source"], record["revision"], record["module"]
    record.update(is_private=False, direct_admission=False, explicit_axiom=False, opaque=False,
                  expression_hash64="4163592787", body_hash64="0")
    raw = tmp_path / "raw" / source
    raw.mkdir(parents=True)
    data = raw / "batch.jsonl"
    inventory = {"record_type": "module_inventory", "discovered": 1, "source": source,
                 "revision": rev, "module": module, "imports": [], "shadowed_module_entries": 0}
    data.write_text(encoded(inventory) + "\n" + encoded(record) + "\n", encoding="utf-8")
    report = {"source": source, "revision": rev, "toolchain": "Lean 4.36.0",
              "modules": {module: "Init/Data/Nat/Gcd.lean", "Init.Unavailable": "Init/Unavailable.lean"},
              "context": {source: {"revision": rev, "modules": [module]}},
              "eligible": [module, "Init.Unavailable"], "selected": [module, "Init.Unavailable"],
              "missing_compiled_artifact": ["Init.Unavailable"],
              "batches": [{"modules": [module], "returncode": 0, "raw": data.name,
                           "sha256": checksum(data)}]}
    write(raw / "extraction.json", report)
    return raw.parent, data


def test_partition_generation_is_reproducible_searchable_and_atomic(tmp_path):
    raw, data = materialize_gcd(tmp_path)
    output = tmp_path / "corpus"
    result = build([raw], output)
    generation = result["generation"]
    assert build([raw], output, rebuild=True)["generation"] == generation
    assert build([raw], output)["reused"]
    assert check(output)["declarations"] == 1
    manifest = read(output / generation / "manifest.json")
    source = manifest["sources"][0]
    module_paths = read(output / generation / source["module_inventory"]["path"])
    assert module_paths["Init.Unavailable"]["discovered"] is None
    assert source["complete"] is False
    guessed = search(SimpleNamespace(corpus=output, limit=5, concept="greatest-common-divisor",
                                     declaration=None, terms=None))
    assert [(r["name"], r["role"], r["state"]) for r in guessed] == [
        ("Nat.gcd", "implementation", "reviewed")]
    rdf = output / generation / source["partitions"][0]["rdf"]["path"]
    content = gzip.decompress(rdf.read_bytes())
    assert b"formalDefinitionDependsOn" in content
    assert b"skos/core#broader" not in content
    with pytest.raises(ValueError, match="incomplete"):
        build([raw], output, require_complete=True)
    data.write_bytes(data.read_bytes() + b"\n")
    with pytest.raises(ValueError, match="Changed raw extraction"):
        build([raw], output)
    assert read(output / "current.json")["generation"] == generation


def test_duplicate_compiler_observations_require_identical_evidence(tmp_path):
    from pipeline.formal_partitions import rows

    raw, data = materialize_gcd(tmp_path)
    report_file = data.parent / "extraction.json"
    report = read(report_file)
    inventory, row = list(rows(data))
    row.update(name="Nat.gcd.congr_simp", kind="theorem", source_range=None, documentation=None)
    alias_module = "Init.Unavailable"
    alias_data = data.with_name("alias.jsonl")
    data.write_text(encoded(inventory) + "\n" + encoded(row) + "\n")
    alias_data.write_text(encoded(inventory | {"module": alias_module}) + "\n"
                          + encoded(row | {"module": alias_module}) + "\n")
    report["batches"][0]["sha256"] = checksum(data)
    report["batches"].append({"raw": alias_data.name, "sha256": checksum(alias_data),
                              "returncode": 0, "modules": [alias_module]})
    report["missing_compiled_artifact"] = []
    write(report_file, report)
    output = tmp_path / "corpus"
    build([raw], output, require_complete=True)
    result = read(output / read(output / "current.json")["generation"] / "manifest.json")
    assert result["sources"][0]["declarations"] == {
        "discovered": 2, "imported": 1, "excluded": 1, "failed": 0,
    }
    alias_data.write_text(encoded(inventory | {"module": alias_module}) + "\n"
                          + encoded(row | {"module": alias_module, "body_hash64": "42"}) + "\n")
    report["batches"][1]["sha256"] = checksum(alias_data)
    write(report_file, report)
    with pytest.raises(ValueError, match="Conflicting declaration identity"):
        build([raw], output)

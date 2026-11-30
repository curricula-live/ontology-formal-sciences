import gzip
import json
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


def test_conflicting_instance_references_resolve_to_the_observed_module():
    from pipeline.formal_partitions import OBSERVATION_POLICY, observation_scopes

    row = read(OBSERVATION_POLICY)["decisions"][0]
    owner = row["source"], row["revision"]
    name, retained, alternate = row["name"], row["retained_module"], row["excluded_module"]
    other = alternate + ".Alternate"
    context = {retained: owner, alternate: owner, other: owner}
    names = {name: retained}
    scopes = observation_scopes([row, dict(row, excluded_module=other)])
    assert set(scopes[(*owner, name)]) == {retained, alternate, other}
    excluded = {(*owner, name): {alternate, other}}
    local = resolver(owner, context, {}, {alternate}, names, {owner: names}, excluded=excluded)
    imported = resolver(owner, context, {name: alternate}, set(), names, {owner: names}, excluded=excluded)
    original = resolver(owner, context, {name: retained}, set(), names, {owner: names}, excluded=excluded)
    other_import = resolver(owner, context, {name: other}, {alternate}, names, {owner: names}, excluded=excluded)
    assert imported(name) == local(name)
    assert imported(name)[1] == "excluded-conflicting-observation"
    assert "/excluded-declaration/" in str(imported(name)[0])
    assert original(name)[1] == "imported"
    assert imported(name)[0] != original(name)[0]
    assert other_import(name)[1] == "excluded-conflicting-observation"
    assert imported(name)[0] != other_import(name)[0]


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


@pytest.mark.parametrize("suffix", ["congr_simp", "hcongr_3", "_simp_1"])
def test_duplicate_compiler_observations_require_identical_evidence(tmp_path, suffix):
    from pipeline.formal_partitions import rows

    raw, data = materialize_gcd(tmp_path)
    report_file = data.parent / "extraction.json"
    report = read(report_file)
    inventory, row = list(rows(data))
    row.update(name=f"Nat.gcd.{suffix}", kind="theorem", source_range=None, documentation=None,
               is_generated_or_internal=suffix == "_simp_1")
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


def test_incremental_delta_and_portable_archive(tmp_path):
    from pipeline.formal_artifacts import pack, restore
    from pipeline.formal_incremental import combine
    from pipeline.formal_partitions import rows

    base, raw = materialize_gcd(tmp_path)
    extraction = read(raw.parent / "extraction.json")
    source = extraction["source"]
    new = "Init.Unavailable"
    delta_root = tmp_path / "delta"
    delta = delta_root / source / "delta.jsonl"
    delta.parent.mkdir(parents=True)
    inventory, row = list(rows(raw))
    delta.write_text(encoded(inventory | {"module": new}) + "\n"
                     + encoded(row | {"module": new, "name": "Nat.gcdExample"}) + "\n")
    write(delta.parent / "extraction.json", extraction | {
        "selected": [new], "missing_compiled_artifact": [],
        "context": {source: {"revision": extraction["revision"], "modules": [new]}},
        "batches": [{"raw": delta.name, "sha256": checksum(delta), "returncode": 0, "modules": [new]}],
    })
    merged = tmp_path / "merged"
    assert combine(base, delta_root, merged) == {source: {"base": 1, "delta": 1}}
    output = tmp_path / "corpus"
    generation = build([merged], output, require_complete=True)["generation"]
    assert checksum(raw) == extraction["batches"][0]["sha256"]
    assert check(output)["declarations"] == 2
    archive = pack(output, tmp_path / "archives")
    assert pack(output, tmp_path / "archives") == archive
    path = tmp_path / "archives" / f"{generation}.tar"
    recovered = tmp_path / "restored"
    assert restore(path, recovered, generation, archive["archive_sha256"])["declarations"] == 2
    with pytest.raises(ValueError, match="Archive checksum differs"):
        restore(path, recovered, generation, "0" * 64)
    assert read(recovered / "current.json")["generation"] == generation


def test_corpus_discovery_is_deterministic_and_keeps_candidates_out_of_asserted_rdf(tmp_path):
    from pipeline.formal_discovery import artifact, search as discover, tokens

    raw, _ = materialize_gcd(tmp_path)
    corpus = tmp_path / "corpus"
    build([raw], corpus)
    out = tmp_path / "discovery"
    first = discover(corpus, out)
    assert discover(corpus, out) == first
    with gzip.open(out / "canonical-candidates.jsonl.gz", "rt", encoding="utf-8") as stream:
        rows = {entry["concept"]: entry for entry in map(json.loads, stream)}
    assert "greatest-common-divisor" in rows
    assert len(rows) == read(ROOT / "dist/manifest.json")["concepts"]
    assert tokens("Büchi ωLanguage") == ("buchi", "omega", "language")
    assert artifact("Lean.Parser.Term", "Lean.Parser.Term.app")
    assert not artifact("Cslib.Computability.Automata", "Cslib.Automata.NA.Buchi")


def test_source_archive_parts_recover_independently_and_preserve_generation(tmp_path):
    from pipeline.formal_archive_parts import pack_parts, restore_parts, selected_parts

    raw, _ = materialize_gcd(tmp_path)
    corpus, storage = tmp_path / "corpus", tmp_path / "parts"
    build([raw], corpus)
    index = pack_parts(corpus, storage, target=40000)
    assert pack_parts(corpus, storage, target=40000) == index
    generation = index["generation"]
    manifest = storage / f"{generation}-parts.json"
    assert restore_parts(manifest, storage, tmp_path / "restored")["declarations"] == 1
    selected = tmp_path / "selected"
    for part in index["parts"]:
        if part["group"] == "catalog":
            (storage / part["filename"]).unlink()
    assert restore_parts(manifest, storage, selected, sources=["lean-core"])["groups"] == ["lean-core"]
    assert not (selected / "current.json").exists()
    native = next(part for part in selected_parts(index, ["lean-core"]) if part["group"] == "lean-core")
    with (storage / native["filename"]).open("ab") as output:
        output.write(b"changed")
    with pytest.raises(ValueError, match="Archive part checksum differs"):
        restore_parts(manifest, storage, selected, sources=["lean-core"])


def test_scoped_discovery_can_recover_leads_without_recognizing_homonyms():
    from pipeline.formal_discovery import contextual_evidence, tokens

    normal_form = tokens("normal form")
    assert contextual_evidence(normal_form, tokens("term rewriting"), tokens("unique_normal_form"),
                               tokens("SKI.unique_normal_form"), " a normal form is redex free ",
                               set(tokens("RedexFree"))) == ["redex"]
    assert contextual_evidence(tokens("error"), tokens("statistical models"), tokens("error"),
                               tokens("PACLearning.error"), " prediction error under a joint distribution ",
                               set(tokens("MeasureTheory.Measure"))) == ["measure"]
    assert not contextual_evidence(tokens("scheme"), tokens("programming language"), tokens("Scheme"),
                                   tokens("Commitment.Scheme"), " a commitment scheme ",
                                   set(tokens("commitment scheme")))

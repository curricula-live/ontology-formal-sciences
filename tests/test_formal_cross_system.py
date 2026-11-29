import gzip
import json

import pytest

from pipeline.common import checksum, write
from pipeline.formal_conjecture_index import ATTRIBUTES, PROOF, mask_comments
from pipeline.formal_metamath import statements
from pipeline.formal_partitions import build
from pipeline.formal_select import fetch, select
from pipeline.formal_update import compare

from test_formal_library import materialize_gcd


def test_pinned_metamath_record_keeps_premises_and_native_references():
    records = list(statements("""
    $c wff |- $.
    $v x y $.
    fx $f wff x $.
    fy $f wff y $.
    ax $a |- x $.
    ${
      $d x y $.
      ey $e |- y $.
      scoped $p |- x $= ( ax ) AD $.
    $}
    plain $p |- x $= fx ax $.
    """))
    _, scoped, plain = records
    assert scoped[3] == [("fx", ["wff", "x"]), ("fy", ["wff", "y"]), ("ey", ["|-", "y"])]
    assert scoped[4] == [("x", "y")]
    assert scoped[6] == plain[6] == ["ax"]
    assert plain[3] == [("fx", ["wff", "x"])]
    assert not plain[4]


def test_client_selects_only_reviewed_shards_and_rejects_off_manifest_paths(tmp_path):
    raw, _ = materialize_gcd(tmp_path)
    corpus = tmp_path / "corpus"
    generation = build([raw], corpus)["generation"]
    plan = select(corpus, ["greatest-common-divisor", "unmapped"])
    assert plan["generation"] == generation
    assert plan["concepts"]["unmapped"] == []
    assert [w["name"] for w in plan["concepts"]["greatest-common-divisor"]] == ["Nat.gcd"]
    assert len(plan["shards"]) == 2
    root = corpus / generation
    assert all(checksum(root / item["path"]) == item["sha256"] for item in plan["shards"])
    with pytest.raises(ValueError, match="absent from"):
        fetch(root / "manifest.json", generation, "https://example.org", ["../unsafe"], tmp_path / "out")
    with pytest.raises(ValueError, match="Pinned generation"):
        fetch(root / "manifest.json", "a" * 64, "https://example.org", [], tmp_path / "out")


def test_revision_diff_distinguishes_proof_body_changes_from_selection(tmp_path):
    def fixture(name, revision, data, modules):
        root = tmp_path / name
        root.mkdir()
        manifest = root / "manifest.json"
        module_inventory = root / "inventory.json"
        shard = root / "declarations.jsonl.gz"
        write(module_inventory, {m: {"status": s} for m, s in modules.items()})
        with gzip.open(shard, "wt") as out:
            for decl, module, statement, body in data:
                out.write(json.dumps(dict(name=decl, module=module, statement_fingerprint=statement,
                                          body_fingerprint=body)) + "\n")
        write(manifest, dict(sources=[dict(
            source="lean-core", revision=revision,
            module_inventory=dict(path=module_inventory.name, sha256=checksum(module_inventory)),
            partitions=[dict(declarations=dict(path=shard.name, sha256=checksum(shard)))])]))
        return root

    original = fixture("original", "a" * 40, [("M.p", "M", "s", "body"),
                       ("M.q", "M", "s", "q"), ("U.r", "U", "s", "u")],
                       {"M": "processed", "U": "processed"})
    successor = fixture("successor", "b" * 40, [("M.p", "M", "s", "different"),
                        ("M.s", "M", "s", "v")], {"M": "processed", "U": "outside-selection"})
    result = compare(original, successor, "lean-core")
    assert result["counts"] == {"changed-body": 1, "removed": 1, "added": 1, "unobserved": 1}
    change = result["changes"][0]
    assert change["before"] != change["after"] and change["stable_id"].endswith("/M.p")


def test_conjecture_annotations_keep_source_scope_and_skip_comments():
    source = '''/- /- nested -/
@[category research solved]
theorem hidden : True := trivial
-/
@[category research open, conditional formal_proof using lean4 at "https://example.org/formal"]
theorem visible : True := by sorry
'''
    hits = list(ATTRIBUTES.finditer(mask_comments(source)))
    assert [hit["name"] for hit in hits] == ["visible"]
    assert source.count("\n", 0, hits[0].start("kind")) == 5
    assert PROOF.findall(hits[0]["attributes"]) == [("conditional ", "lean4", "https://example.org/formal")]

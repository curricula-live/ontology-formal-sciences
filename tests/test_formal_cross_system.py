import pytest

from pipeline.common import checksum
from pipeline.formal_metamath import statements
from pipeline.formal_partitions import build
from pipeline.formal_select import fetch, select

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

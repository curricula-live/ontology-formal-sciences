"""Regression against the pinned native fixture, without recompilation."""
import json
from pathlib import Path
import tarfile
import pytest
from pipeline.formal_provision import provision, sha

ROOT = Path(__file__).resolve().parents[1]
GEN = "b48fba25cd30777f713149938bfdd524fba614950e2dba89716a97203295ab90"
SHARD = "tcslib/0fbb65f2072e5cea340e1f69e0bdcd57cd56945b/0000-TCSlib.Programs.jsonl.gz"
REV = "https://curricula.live/id/formal-sciences/formal/tcslib/revision/0fbb65f2072e5cea340e1f69e0bdcd57cd56945b/declaration/WordRAM.Instr.reject"


@pytest.fixture
def corpus(tmp_path):
    source = tmp_path / "source"
    source.mkdir()
    with tarfile.open(ROOT / "integration/formal-native-selected-rc5.tar.gz") as archive:
        archive.extractall(source, filter="data")
    return source


def test_reproducible_provision(corpus, tmp_path):
    left, right = tmp_path / "left", tmp_path / "right"
    a = provision(corpus, GEN, left, [SHARD], require_revisions=[REV])
    b = provision(corpus, GEN, right, [SHARD], require_revisions=[REV])
    assert a == b
    assert a["declarations"] == 65 and a["required_revisions_found"] == [REV]
    assert sha(left / "manifest.json") == GEN
    assert {str(p.relative_to(left)): sha(p) for p in left.rglob("*") if p.is_file()} == {
        str(p.relative_to(right)): sha(p) for p in right.rglob("*") if p.is_file()
    }


def test_reject_corrupt_or_unselected(corpus, tmp_path):
    with pytest.raises(ValueError):
        provision(corpus, "0" * 64, tmp_path / "bad", [SHARD])
    with pytest.raises(ValueError):
        provision(corpus, GEN, tmp_path / "bad", ["../unsafe.jsonl.gz"])
    with pytest.raises(ValueError):
        provision(corpus, GEN, tmp_path / "bad", [SHARD], require_revisions=[REV + "missing"])
    (corpus / SHARD).write_bytes(b"corrupt")
    with pytest.raises(ValueError):
        provision(corpus, GEN, tmp_path / "bad", [SHARD])
    assert not (tmp_path / "bad").exists()

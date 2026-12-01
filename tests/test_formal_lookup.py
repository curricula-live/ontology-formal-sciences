import json
import tarfile
from pathlib import Path
import pytest
from pipeline.common import ROOT, checksum
from pipeline.formal_lookup import lookup

GENERATION = "b48fba25cd30777f713149938bfdd524fba614950e2dba89716a97203295ab90"
SHARD = "tcslib/0fbb65f2072e5cea340e1f69e0bdcd57cd56945b/0000-TCSlib.Programs.jsonl.gz"
TARGET = "https://curricula.live/id/formal-sciences/formal/tcslib/revision/0fbb65f2072e5cea340e1f69e0bdcd57cd56945b/declaration/WordRAM.Instr.reject"

@pytest.fixture
def corpus(tmp_path):
    with tarfile.open(ROOT / "integration/formal-native-selected-rc5.tar.gz") as tar:
        tar.extractall(tmp_path, filter="data")
    assert checksum(tmp_path / "manifest.json") == GENERATION
    return tmp_path

def test_actual_native_dependency(corpus):
    found = lookup(corpus, GENERATION, TARGET, [SHARD])
    assert found["availability"] == "FOUND_NATIVE_DECLARATION"
    assert found["declaration"]["kind"] == "constructor"
    assert found["declaration"]["formal_system"] == "Lean 4"
    assert found["declaration"]["elaborated_type"] == "WordRAM.Instr"
    assert found["declaration"]["source_url"].endswith("/TCSlib/Programs/WordRAM/Basic.lean")
    assert found["review_status"] == "not-evaluated-by-this-lookup"
    assert lookup(corpus, GENERATION, TARGET+"Missing", [SHARD])["availability"] == "NOT_IN_SELECTED_SHARDS"

def test_missing_corrupt_and_unpinned_partition(corpus):
    with pytest.raises(ValueError, match="generation"):
        lookup(corpus, "0"*64, TARGET, [SHARD])
    with pytest.raises(ValueError, match="absent"):
        lookup(corpus, GENERATION, TARGET, ["../other"])
    file = corpus / SHARD
    file.write_bytes(b"corrupt")
    with pytest.raises(ValueError, match="modified"):
        lookup(corpus, GENERATION, TARGET, [SHARD])
    file.unlink()
    assert lookup(corpus, GENERATION, TARGET, [SHARD])["availability"] == "LOCAL_PARTITION_UNAVAILABLE"

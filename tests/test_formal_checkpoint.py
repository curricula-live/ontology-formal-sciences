import json
from pathlib import Path
import shutil
from types import SimpleNamespace

import pytest

from pipeline.common import ROOT, checksum, read, write
from pipeline.formal_library import batch_groups, module_name
from pipeline.formal_raw_checkpoint import RawSnapshots
from pipeline.formal_restore_primary import retain_existing_batches


class FileStore:
    def __init__(self, root):
        self.root = root

    def put(self, path):
        name = f"{checksum(path)}-{path.name}"
        shutil.copyfile(path, self.root / name)
        return {"asset_name": name}

    def assets(self):
        return {path.name: {"name": path.name} for path in self.root.iterdir()}

    def retrieve(self, asset, digest, destination):
        source = self.root / asset["name"]
        assert checksum(source) == digest
        shutil.copyfile(source, destination)


def test_formal_conjecture_module_name_matches_lean_quoted_import_components():
    path = Path("FormalConjectures/Arxiv/2507.17780/1.lean")
    assert module_name(path) == "FormalConjectures.Arxiv.«2507.17780».«1»"
    assert module_name(Path("Mathlib/Tactic/LinearCombination'.olean")) == "Mathlib.Tactic.LinearCombination'"


def test_native_extension_preserves_published_module_observations(tmp_path):
    raw = tmp_path / "batch.jsonl"
    observations = [
        {"record_type": "environment_owner", "module": "External"},
        {"record_type": "module_inventory", "module": "Published"},
        {"record_type": "module_inventory", "module": "Additional"},
    ]
    raw.write_text("".join(json.dumps(row) + "\n" for row in observations))
    digest = checksum(raw)
    existing = {"batches": [{"modules": ["Published"], "returncode": 0}]}
    replay = {"batches": [{"modules": ["Published", "Additional"], "returncode": 0,
                           "raw": raw.name, "sha256": digest, "raw_bytes": raw.stat().st_size}]}
    retain_existing_batches(existing, tmp_path, replay)
    batch, = read(tmp_path / "extraction.json")["batches"]
    filtered = tmp_path / batch["raw"]
    assert batch["modules"] == ["Additional"]
    assert batch["source_batch_sha256"] == digest == checksum(raw)
    assert checksum(filtered) == batch["sha256"]
    assert list(map(json.loads, filtered.read_text().splitlines())) == [observations[0], observations[2]]


def test_native_checkpoint_replays_identical_bytes_without_timing_dependencies(tmp_path):
    remote = tmp_path / "remote"
    remote.mkdir()
    source = tmp_path / "original"
    source.mkdir()
    key = "a" * 64
    raw = source / (key + ".jsonl")
    raw.write_text('{"record_type":"module_inventory"}\n', encoding="utf-8")
    marker = source / (key + ".json")
    entry = {"raw": raw.name, "sha256": checksum(raw), "returncode": 0, "raw_bytes": raw.stat().st_size,
             "modules": ["Init.Test"], "seconds": 3.5}
    write(marker, entry)
    original = RawSnapshots(FileStore(remote), source, "lean-core")
    first = original.save(key)
    write(marker, dict(entry, seconds=9.5))
    assert original.save(key) == first
    target = tmp_path / "restored"
    target.mkdir()
    recovered = RawSnapshots(FileStore(remote), target, "lean-core")
    assert recovered.restore(key)
    assert checksum(target / raw.name) == entry["sha256"]
    assert read(target / marker.name)["modules"] == entry["modules"]
    assert not recovered.restore("b" * 64)
    raw.write_text("changed source\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Invalid raw batch"):
        original.save(key)


@pytest.mark.parametrize("source", ["lean-core", "lean-std", "batteries", "cslib", "mathlib4"])
def test_replay_checks_complete_native_assignment_003_batch_plan(source):
    path = ROOT / "formal/native-inputs-v12.json"
    info = read(path)["sources"][source]
    expected = [batch["modules"] for batch in info["batches"] if batch["returncode"] == 0]
    modules = sorted(module for group in expected for module in group)
    args = SimpleNamespace(plan=path, source=source)
    assert batch_groups(args, info["revision"], modules, modules) == expected
    with pytest.raises(ValueError, match="Compiled inventory differs"):
        batch_groups(args, info["revision"], modules, modules[:-1])

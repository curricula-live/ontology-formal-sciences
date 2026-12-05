import pytest
from pipeline.common import checksum
from pipeline.formal_consumer import build, checked

def test_checked_input_rejects_missing_modified_and_escape(tmp_path):
    root = tmp_path / "corpus"
    root.mkdir()
    content = root / "shard.gz"
    content.write_bytes(b"synthetic negative fixture")
    entry = {"path": "shard.gz", "sha256": checksum(content)}
    assert checked(root, entry) == content
    with pytest.raises(ValueError):
        checked(root, {**entry, "sha256": "0"*64})
    with pytest.raises(ValueError):
        checked(root, {**entry, "path": "missing.gz"})
    outside = tmp_path / "outside.gz"
    outside.write_bytes(content.read_bytes())
    with pytest.raises(ValueError):
        checked(root, {**entry, "path": "../outside.gz"})

def test_generation_pin_and_dirty_output_rejected(tmp_path):
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "manifest.json").write_text("{}")
    with pytest.raises(ValueError, match="generation mismatch"):
        build(tmp_path, "0"*64, corpus, "0"*64, tmp_path / "out")
    out = tmp_path / "out"
    out.mkdir()
    (out / "stale").write_text("stale")
    with pytest.raises(ValueError, match="empty"):
        build(tmp_path, "0"*64, corpus, "0"*64, out)

def test_committed_real_projection(tmp_path):
    import json
    import hashlib
    import tarfile
    from pipeline.common import ROOT, read
    from pipeline.formal_consumer import PROFILE, pack
    archive = ROOT / "integration/formal-consumption-rc5.tar.gz"
    with tarfile.open(archive, "r:gz") as tar:
        manifest = json.load(tar.extractfile("manifest.json"))
        assert manifest["contract"] == PROFILE
        assert manifest["scope"] == "reviewed-evidence-only"
        assert manifest["canonical_manifest_sha256"] == "57269f00045e7840659ce529448da78bbe3fc6400df4de8053a9dbe9a7b26da2"
        assert manifest["corpus_generation"] == read(ROOT / "formal/rc5-final-validation.json")["generation"]
        assert {m.name for m in tar.getmembers()} == {"manifest.json", *manifest["artifacts"]}
        for filename, digest in manifest["artifacts"].items():
            data = tar.extractfile(filename).read()
            assert hashlib.sha256(data).hexdigest() == digest
            (tmp_path / filename).write_bytes(data)
        (tmp_path / "manifest.json").write_bytes(tar.extractfile("manifest.json").read())
    data = read(tmp_path / "reviewed.json")
    by_revision = {row["revision_id"]: row for row in data["declarations"]}
    assert len(by_revision) == manifest["projected_declarations"] == 395
    assert len(data["alignments"]) == manifest["reviewed_alignments"] == 469
    assert len({a["concept"] for a in data["alignments"]}) == manifest["reviewed_concepts"] == 353
    assert {a["revision_id"] for a in data["alignments"]} == by_revision.keys()
    for a in data["alignments"]:
        assert a["state"] == "reviewed"
        assert a["fingerprint"] == by_revision[a["revision_id"]]["statement_fingerprint"]
    assert {r["formal_system"] for r in by_revision.values()} == {"Lean 4","Metamath","Rocq"}
    conjecture = next(r for r in by_revision.values() if r["name"] == "ComplexityTheory.P_ne_NP")
    assert conjecture["direct_admission"] is True
    assert conjecture["mathematical_status"] == "source-reported-open"
    assert any(e["reference_status"] == "unresolved-in-environment"
               for r in by_revision.values() for e in r["dependencies"])
    repacked = tmp_path.parent / "repacked.tar.gz"
    pack(tmp_path, repacked)
    # gzip implementations may differ; the pinned manifest and every inner
    # file must reproduce byte-for-byte, independent of container compression.
    with tarfile.open(repacked, "r:gz") as tar:
        for member in tar.getmembers():
            assert tar.extractfile(member).read() == (tmp_path / member.name).read_bytes()


def test_rc6_projection_remains_bound_to_its_original_canonical_release():
    import json
    import tarfile
    from pipeline.common import ROOT
    archive = ROOT / "integration/formal-consumption-rc6.tar.gz"
    with tarfile.open(archive, "r:gz") as tar:
        manifest = json.load(tar.extractfile("manifest.json"))
        assert manifest["release"] == "formal-consumption-rc6"
        assert manifest["canonical_manifest_sha256"] == "d477f0c4f2401d8ddfba21f12f29e204f172cc2a42b72b72a25b8b817b9af13d"
        assert manifest["canonical_binding"]["asserted_sha256"] == "cd4f68936400626863a4aa32f85b32974cef7835bed676b0a45478dd22a1acb0"
        assert manifest["canonical_binding"]["source_alignments_sha256"] == "373a560fbbef3688b718ad203c713478180da0bda9ef9f9955b587d455386d34"
        assert {member.name for member in tar.getmembers()} == {"manifest.json", *manifest["artifacts"]}

from pipeline.common import ROOT, checksum, read
from pipeline.rc_review import generate, stratify


def test_strata_use_a_total_budget_and_stable_rank():
    rows = [{"id": str(i), "stratum": ["major"] if i < 100 else ["rare"]} for i in range(101)]
    first = stratify(rows, 10, "test seed")
    assert first == stratify(list(reversed(rows)), 10, "test seed")
    assert len(first["sample"]) == 10
    assert first["strata"] == [
        {"stratum": ["major"], "population": 100, "selected": 10},
        {"stratum": ["rare"], "population": 1, "selected": 0},
    ]


def test_candidate_review_packet_is_reproducible_and_unassessed(tmp_path):
    directory = ROOT / "dist"
    generate(directory, tmp_path)
    manifest = read(directory / "manifest.json")
    receipt_name = ("school-pass7-pilot-review-digests.json"
                    if "pass7_chapter_readiness" in manifest["quality"]
                    else "school-pass6-review-digests.json")
    versioned = ROOT / "reviews/quality" / f"school-pass7-review-{checksum(directory / 'manifest.json')}.json"
    receipt_path = versioned if versioned.is_file() else ROOT / "reviews/quality" / receipt_name
    receipt = read(receipt_path)
    assert set(receipt) == {"coverage.json", "independent-review.json"}
    for name, digest in receipt.items():
        assert checksum(tmp_path / name) == digest
    packet = read(tmp_path / "independent-review.json")
    assert packet["manifest_sha256"] == checksum(directory / "manifest.json")
    for entry in packet["representative"].values():
        assert sum(row["selected"] for row in entry["strata"]) == len(entry["sample"])
        assert all(row["assessment"]["verdict"] == "unassessed" for row in entry["sample"])
    for group in ("critical_census", "targeted"):
        assert all(row["assessment"]["verdict"] == "unassessed"
                   for rows in packet[group].values() for row in rows)
    assert packet["critical_census"]["identity_migrations"]

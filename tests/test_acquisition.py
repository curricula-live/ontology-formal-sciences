import csv
import pytest
from rdflib import Graph

from pipeline.acquisition import (C, V, acquire, checksum, convert, digest, propose,
                                  read, resolve, stage, submit, validate)

IRI = str(C["test"])
ENTITIES = {IRI}
X = {"op": "symbol", "value": "x"}
EQ = {"op": "eq", "args": [X, X]}
CLAIM = dict(concept=IRI, kind="Proposition", variant="identity", domains={"x": "Integer"},
             expression=EQ, version=1, conditions=[dict(role="precondition", expression=EQ)])


@pytest.fixture
def registry(tmp_path):
    data = b"first\nsecond\n"
    h = digest(data)
    (tmp_path/"licenses").mkdir()
    (tmp_path/"licenses"/h).write_bytes(data)
    row = dict(url="https://example.org/source", revision="1", reviewer="fixture",
               license="MIT", licenseHash=h, licenseUrl="https://example.org/license",
               acquire="approved", publish="approved", sha256=h, ranges="1-1,2-2")
    path = tmp_path/"sources.csv"
    with path.open("w") as f:
        writer = csv.DictWriter(f, fieldnames=row)
        writer.writeheader()
        writer.writerow(dict(row, acquire="pending"))
        writer.writerow(row)
    calls = []
    def fetch(url):
        calls.append(url)
        return data
    passages = list(acquire(tmp_path, path, fetch))
    assert calls == [row["url"]]
    assert [s for _, s in passages] == ["first", "second"]
    return path, [pid for pid, _ in passages]


def approve(root, pid, c):
    return dict(reviewer="test", digest=submit(root, pid, [c], ENTITIES))


def test_replay_and_rollback(tmp_path, registry):
    path, (a, b) = registry
    approvals = {a: approve(tmp_path, a, CLAIM)}
    assert list(acquire(tmp_path, path)) == [(b, "second")]
    first = stage(tmp_path, approvals, ENTITIES)
    assert checksum(first) == first.stem
    assert stage(tmp_path, approvals, ENTITIES) == first
    graph = Graph().parse(first, format="nt")
    import json
    assert json.loads(str(next(graph.objects(None, V.claimBody)))) == CLAIM
    second = stage(tmp_path, {**approvals, b: approve(tmp_path, b, CLAIM)}, ENTITIES)
    assert second != first and checksum(first) == first.stem
    assert stage(tmp_path, approvals, ENTITIES) == first


def test_abstain(tmp_path, registry):
    path, ids = registry
    for pid in ids:
        propose(tmp_path, pid, "unknown")
        submit(tmp_path, pid, [], ENTITIES)
    assert not list(acquire(tmp_path, path))
    assert resolve([("X", IRI)], "x") == IRI
    assert resolve([("X", IRI), ("x", "other")], "x") is None
    assert convert({"text": "unsupported"})["candidate"] is None


@pytest.mark.parametrize("change", [
    {"concept": "unknown"}, {"kind": "Algorithm"}, {"conditions": [{"role": "other", "expression": EQ}]},
    {"expression": {"op": "unknown", "args": [X, X]}}, {"text": "prose"},
    {"expression": {"op": "eq", "args": [X]}}, {"domains": {}}, {"reviewState": "reviewed"}])
def test_rejected(change):
    with pytest.raises(ValueError):
        validate(dict(CLAIM, **change), ENTITIES)


def test_conflict_and_stale_review(tmp_path, registry):
    _, (a, b) = registry
    approvals = {a: approve(tmp_path, a, CLAIM), b: approve(tmp_path, b, dict(CLAIM, conditions=[]))}
    with pytest.raises(ValueError, match="conflicting"):
        stage(tmp_path, approvals, ENTITIES)
    submit(tmp_path, a, [], ENTITIES)
    with pytest.raises(ValueError, match="stale"):
        stage(tmp_path, {a: approvals[a]}, ENTITIES)


def test_provenance(tmp_path, registry):
    _, (a, _) = registry
    approval = approve(tmp_path, a, CLAIM)
    path = tmp_path/"passages"/(a+".json")
    path.write_text("{}")
    with pytest.raises(ValueError, match="evidence"):
        stage(tmp_path, {a: approval}, ENTITIES)


def test_license_rechecked(tmp_path, registry):
    _, (a, _) = registry
    approval = approve(tmp_path, a, CLAIM)
    next((tmp_path/"licenses").iterdir()).write_text("changed")
    with pytest.raises(ValueError, match="license"):
        stage(tmp_path, {a: approval}, ENTITIES)

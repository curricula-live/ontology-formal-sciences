from pipeline import formal_rocq


def test_native_inventory_preserves_missing_compiler_artifacts(tmp_path, monkeypatch):
    checkout = tmp_path / "checkout"
    checkout.mkdir()
    output = tmp_path / "raw"
    pin = formal_rocq.read(formal_rocq.SOURCES)["sources"][formal_rocq.SOURCE]
    license = formal_rocq.SOURCES.with_name("rocq-undecidability-MPL-2.0.txt")
    (checkout / "LICENSE").write_bytes(license.read_bytes())
    responses = {
        ("rev-parse", "HEAD"): pin["revision"],
        ("status", "--porcelain", "--untracked-files=no"): "",
        ("ls-files", "--", "theories"): "theories/Synthetic/Compiled.v\ntheories/Synthetic/Missing.v",
    }
    monkeypatch.setattr(formal_rocq, "git", lambda _checkout, *args: responses[args])
    theory = checkout / "theories" / "Synthetic"
    theory.mkdir(parents=True)
    for suffix in (".v", ".vo", ".glob"):
        (theory / ("Compiled" + suffix)).write_text("fixture")
    monkeypatch.setattr(formal_rocq, "native_globals", lambda *_: ({}, []))
    monkeypatch.setattr(formal_rocq, "native_probe", lambda *_: [])

    report = formal_rocq.extract(checkout, output, ["Undecidability.Synthetic."])

    assert report["missing_compiled_artifact"] == ["Undecidability.Synthetic.Missing"]
    assert report["batches"][0]["modules"] == ["Undecidability.Synthetic.Compiled"]
    assert formal_rocq.read(output / formal_rocq.SOURCE / "extraction.json") == report

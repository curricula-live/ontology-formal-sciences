"""Create a qualified Java staging installation receipt and deterministic archives."""
import argparse
import gzip
import json
from pathlib import Path
import shutil
import subprocess
import tarfile

ROOT = Path(__file__).resolve().parents[1]
import sys
sys.path.insert(0, str(ROOT))

from pipeline.common import checksum, read, write
from pipeline.package_check import verify


def archive(source, target):
    with target.open("xb") as raw, gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as zipped:
        with tarfile.open(fileobj=zipped, mode="w", format=tarfile.PAX_FORMAT) as tar:
            for path in sorted(source.rglob("*")):
                if path.is_file():
                    item = tarfile.TarInfo(path.relative_to(source).as_posix())
                    item.size = path.stat().st_size
                    item.mode = 0o644
                    with path.open("rb") as stream:
                        tar.addfile(item, stream)


def assemble(output, pass_number=3):
    package = ROOT / "dist"
    projection = output / "formal-projection"
    qualification = read(output / "formal-qualification.json")
    projection_archive = output / f"formal-consumption-pass{pass_number}.tar.gz"
    candidate = read(package / "manifest.json")
    canonical_digest = checksum(package / "manifest.json")
    verify(package, canonical_digest)
    evidence = read(projection / "manifest.json")
    projection_digest = checksum(projection / "manifest.json")
    if (canonical_digest != evidence["canonical_manifest_sha256"]
            or qualification["canonical_manifest_sha256"] != canonical_digest
            or qualification["projection_manifest_sha256"] != projection_digest
            or qualification["projection_archive_sha256"] != checksum(projection_archive)):
        raise ValueError("The reviewed formal package is misbound")
    if subprocess.check_output(["git", "status", "--porcelain", "--", "dist"], cwd=ROOT, text=True):
        raise ValueError("Commit the final dist directory before producing an activation receipt")
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    bundle = output / "staging-bundle"
    bundle.mkdir()
    canonical = bundle / "canonical"
    shutil.copytree(package, canonical)
    shutil.copytree(projection, bundle / "reviewed")
    for name in ("LICENSE", "NOTICE.md"):
        shutil.copyfile(ROOT / name, canonical / name)
    receipt = {
        "contract": "curricula.knowledge-installation/v1", "producer": "formal-sciences",
        "canonical_contract": candidate["contract"], "canonical_version": candidate["version"],
        "canonical_commit": commit, "canonical_manifest_sha256": canonical_digest,
        "canonical_rights": {name: checksum(canonical / name) for name in ("LICENSE", "NOTICE.md")},
        "projection_contract": evidence["contract"], "projection_manifest_sha256": projection_digest,
        "projection_source_commit": commit, "projection_archive_sha256": checksum(projection_archive),
        "corpus_contract": evidence["corpus_contract"], "corpus_generation": evidence["corpus_generation"],
        "native_shards": [], "scope": "staging", "approval": "candidate",
    }
    write(bundle / "receipt.json", receipt)
    archive(package, output / f"formal-sciences-pass{pass_number}.tar.gz")
    archive(bundle, output / f"formal-sciences-pass{pass_number}-staging-bundle.tar.gz")
    print(json.dumps({"receipt_sha256": checksum(bundle / "receipt.json"), "canonical_commit": commit}, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--pass-number", type=int, default=3, choices=(3, 4, 5, 6))
    args = parser.parse_args()
    assemble(args.output, args.pass_number)

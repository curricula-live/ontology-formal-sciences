"""Retain checksum-verified native extraction batches for interrupted jobs."""
import gzip
import io
import json
from pathlib import Path
import re
import shutil
import sys
import tarfile
import tempfile

from pipeline.common import checksum, read


class RawSnapshots:
    def __init__(self, store, directory, source):
        if not re.fullmatch(r"[a-z0-9-]+", source):
            raise ValueError("Unsupported source identifier")
        self.store = store
        self.directory = directory
        self.source = source

    def filename(self, key):
        if not re.fullmatch(r"[a-f0-9]{64}", key):
            raise ValueError("Invalid native batch key")
        return f"raw-{self.source}-{key}.tar.gz"

    def restore(self, key):
        filename = self.filename(key)
        matches = [item for name, item in self.store.assets().items() if name.endswith("-" + filename)]
        if not matches:
            return False
        if len(matches) != 1:
            raise ValueError(f"Ambiguous durable checkpoint: {filename}")
        asset = matches[0]
        digest = asset["name"].removesuffix("-" + filename)
        if not re.fullmatch(r"[a-f0-9]{64}", digest):
            raise ValueError(f"Missing checkpoint digest: {filename}")
        with tempfile.TemporaryDirectory(dir=self.directory, prefix=".restore-") as tmp:
            stage = Path(tmp)
            archive = stage / filename
            self.store.retrieve(asset, digest, archive)
            members = [key + ".jsonl", key + ".json"]
            with tarfile.open(archive, "r:gz") as tar:
                entries = tar.getmembers()
                if sorted(m.name for m in entries) != sorted(members) or not all(m.isfile() for m in entries):
                    raise ValueError(f"Unexpected contents in {filename}")
                for entry in entries:
                    with tar.extractfile(entry) as incoming, (stage / entry.name).open("xb") as outgoing:
                        shutil.copyfileobj(incoming, outgoing)
            self.validate(stage, key)
            for name in members:
                (stage / name).replace(self.directory / name)
        print(f"Restored native checkpoint {asset['name']}", file=sys.stderr, flush=True)
        return True

    @staticmethod
    def validate(directory, key):
        raw = directory / (key + ".jsonl")
        marker = read(directory / (key + ".json"))
        if (marker["raw"] != raw.name or marker["sha256"] != checksum(raw)
                or marker["returncode"] != 0 or marker["raw_bytes"] != raw.stat().st_size):
            raise ValueError(f"Invalid raw batch marker: {key}")

    def save(self, key):
        name = self.filename(key)
        self.validate(self.directory, key)
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / name
            marker = read(self.directory / (key + ".json"))
            durable = {field: marker[field] for field in ("modules", "raw", "returncode", "sha256", "raw_bytes")}
            payload = (json.dumps(durable, ensure_ascii=False, sort_keys=True) + "\n").encode()
            with archive.open("wb") as file, gzip.GzipFile(
                    filename="", mode="wb", fileobj=file, mtime=0, compresslevel=3) as stream, \
                    tarfile.open(fileobj=stream, mode="w") as tar:
                raw = tarfile.TarInfo(key + ".jsonl")
                raw.size = durable["raw_bytes"]
                with (self.directory / raw.name).open("rb") as data:
                    tar.addfile(raw, data)
                mark = tarfile.TarInfo(key + ".json")
                mark.size = len(payload)
                tar.addfile(mark, io.BytesIO(payload))
            receipt = self.store.put(archive)
        print(f"Retained native checkpoint {receipt['asset_name']}", file=sys.stderr, flush=True)
        return receipt

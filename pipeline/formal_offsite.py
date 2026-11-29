"""Store and verify content-addressed corpus checkpoints in a GitHub draft release."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import tempfile
from urllib.parse import urlencode

from pipeline.common import checksum

TAG = "formal-corpus-checkpoints-rc4"
REPO = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")
FILENAME = re.compile(r"[A-Za-z0-9_.-]+")


class DraftStore:
    def __init__(self, repository, commit):
        if not REPO.fullmatch(repository) or not re.fullmatch("[a-f0-9]{40}", commit):
            raise ValueError("Supply an exact GitHub repository and commit")
        self.base = f"repos/{repository}/releases"
        self.release = self._release(commit)

    @staticmethod
    def api(*args, payload=None):
        response = subprocess.run(["gh", "api", *args], check=True, text=True, capture_output=True,
                                  input=json.dumps(payload) if payload is not None else None)
        return json.loads(response.stdout)

    def _release(self, commit):
        pages = self.api("--paginate", "--slurp", self.base)
        matches = [row for page in pages for row in page if row["tag_name"] == TAG]
        if matches:
            if len(matches) != 1 or not matches[0]["draft"]:
                raise ValueError(f"Found a release outside the draft checkpoint contract for {TAG}")
            return matches[0]
        return self.api(self.base, "--method", "POST", "--input", "-", payload={
            "tag_name": TAG,
            "target_commitish": commit,
            "name": "Formal corpus checkpoints",
            "body": "Content-addressed Assignment 004 build inputs and corpus archives. Keep this release in draft.",
            "draft": True,
        })

    def assets(self):
        pages = self.api("--paginate", "--slurp", f"{self.base}/{self.release['id']}/assets")
        return {asset["name"]: asset for page in pages for asset in page}

    def get(self, digest, filename, destination):
        if not re.fullmatch(r"[a-f0-9]{64}", digest) or not FILENAME.fullmatch(filename):
            raise ValueError("Supply an exact draft checkpoint digest and filename")
        name = f"{digest}-{filename}"
        asset = self.assets().get(name)
        if asset is None:
            raise ValueError(f"Draft checkpoint is unavailable: {name}")
        self.retrieve(asset, digest, destination)

    def put(self, path):
        if not FILENAME.fullmatch(path.name):
            raise ValueError(f"Unsupported asset name: {path.name}")
        size = path.stat().st_size
        if size >= 2 * 1024 ** 3:
            raise ValueError(f"Asset needs partitioning to fit the GitHub upload limit: {path}")
        digest = checksum(path)
        name = f"{digest}-{path.name}"
        asset = self.assets().get(name)
        if asset is None:
            url = self.release["upload_url"].removesuffix("{?name,label}")
            if not url.startswith("https://uploads.github.com/"):
                raise ValueError("Unexpected release upload destination")
            asset = self.api(f"{url}?{urlencode({'name': name})}", "--method", "POST",
                             "-H", "Content-Type: application/octet-stream", "--input", str(path))
        if asset["size"] != size or asset.get("digest") not in {None, f"sha256:{digest}"}:
            raise ValueError(f"Remote asset metadata disagrees with {path}")
        self.retrieve(asset, digest)
        return {"release": self.release["html_url"], "asset_id": asset["id"], "asset_name": name,
                "sha256": digest, "bytes": size, "round_trip_verified": True}

    def retrieve(self, asset, digest, destination=None):
        folder = destination.parent if destination is not None else None
        with tempfile.TemporaryDirectory(dir=folder) as tmp:
            fetched = Path(tmp) / "asset"
            with fetched.open("wb") as output:
                subprocess.run(["gh", "api", f"{self.base}/assets/{asset['id']}",
                                "-H", "Accept: application/octet-stream"], check=True, stdout=output)
            if fetched.stat().st_size != asset["size"] or checksum(fetched) != digest:
                raise ValueError(f"Downloaded asset differs from pinned digest: {asset['name']}")
            if destination is not None:
                fetched.replace(destination)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository")
    parser.add_argument("commit")
    parser.add_argument("files", nargs="+", type=Path)
    args = parser.parse_args()
    store = DraftStore(args.repository, args.commit)
    for file in args.files:
        print(json.dumps(store.put(file)), flush=True)

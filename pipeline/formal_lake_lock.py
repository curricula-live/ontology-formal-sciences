"""Fetch the exact dependencies from a Lake workspace lock without full Git history."""
import argparse
from pathlib import Path
import re
import subprocess

from pipeline.common import read


def git(directory, *args):
    return subprocess.check_output(["git", "-C", directory, *args], text=True).strip()


def fetch(workspace):
    workspace = workspace.resolve()
    lock = read(workspace / "lake-manifest.json")
    packages = (workspace / lock["packagesDir"]).resolve()
    if not packages.is_relative_to(workspace):
        raise ValueError("Lake package directory must stay within its workspace")
    result = {}
    for dependency in lock["packages"]:
        name, revision = dependency["name"].strip("«»"), dependency["rev"]
        if (dependency["type"] != "git" or not re.fullmatch(r"[A-Za-z0-9_.-]+", name)
                or name in {".", ".."} or not re.fullmatch("[a-f0-9]{40}", revision)):
            raise ValueError(f"Unsupported Lake dependency {name}")
        directory = packages / name
        if directory.resolve() != directory:
            raise ValueError(f"Lake package directory is a symlink: {directory}")
        directory.mkdir(parents=True, exist_ok=True)
        if not (directory / ".git").is_dir():
            if any(directory.iterdir()):
                raise ValueError(f"Existing non-Git package: {directory}")
            git(directory, "init", "-q")
            git(directory, "remote", "add", "origin", dependency["url"])
        if git(directory, "status", "--porcelain", "--untracked-files=no"):
            raise ValueError(f"Dirty Lake dependency: {name}")
        if subprocess.run(["git", "-C", directory, "cat-file", "-e", revision + "^{commit}"],
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode:
            git(directory, "fetch", "--depth=1", dependency["url"], revision)
        git(directory, "checkout", "--quiet", "--detach", revision)
        if git(directory, "rev-parse", "HEAD") != revision:
            raise ValueError(f"Lake dependency pin mismatch: {name}")
        result[name] = revision
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace", type=Path)
    args = parser.parse_args()
    for name, revision in fetch(args.workspace).items():
        print(name, revision, flush=True)

"""Optional public-source regression test. Never import or run a target project."""
import ast
import hashlib
import json
import os
from pathlib import Path
import subprocess

import pytest

from bt11_dev_mcp.scanner import scan_legacy_bt

PROJECTS = json.loads(Path(__file__).with_name("corpus.json").read_text())


def fetch(repo, sha, directory):
    # Use an anonymous shallow fetch and check out only Python blobs.
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_CONFIG_NOSYSTEM="1")

    def git(*args, data=None):
        subprocess.run(["git", "-c", "credential.helper=", *args],
                       env=env, check=True, cwd=directory, timeout=900, input=data)

    directory.mkdir()
    git("init", "--quiet")
    git("remote", "add", "origin", f"https://github.com/{repo}.git")
    git("config", "remote.origin.promisor", "true")
    git("config", "remote.origin.partialclonefilter", "blob:none")
    git("fetch", "--quiet", "--filter=blob:none", "--depth=1", "origin", sha)
    # A partial checkout can otherwise make a separate network request per file.
    blobs = sorted(set(python_blobs(directory, sha).values()))
    if blobs:
        git("fetch", "--quiet", "--no-tags", "--no-write-fetch-head", "--stdin", "origin",
            data=("\n".join(blobs) + "\n").encode())
    git("checkout", "--quiet", sha, "--", "*.py")


def python_blobs(root, sha):
    listing = subprocess.check_output(["git", "ls-tree", "-rz", sha], cwd=root)
    expected = {}
    for row in listing.split(b"\0"):
        if not row:
            continue
        meta, path = row.decode().split("\t", 1)
        mode, _, blob = meta.split()
        if path.endswith(".py") and mode in {"100644", "100755"}:
            expected[path] = blob
    return expected


def verify_sources(root, sha):
    # Compare all regular Python files with their Git blob IDs, including cached runs.
    expected = python_blobs(root, sha)
    files = {p.relative_to(root).as_posix(): p for p in root.rglob("*.py") if not p.is_symlink()}
    assert files.keys() == expected.keys()
    for name, path in files.items():
        raw = path.read_bytes()
        assert hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest() == expected[name], name
    return len(files)


def score(root, spec, scan=scan_legacy_bt):
    expected = set()
    for path, sites in spec["sites"].items():
        tree = ast.parse((root / path).read_bytes())
        calls = {(n.func.lineno, n.func.attr) for n in ast.walk(tree)
                 if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)}
        for site in sites.split():
            line, method = site.split(":")
            assert (int(line), method) in calls, (path, site)
            expected.add((path, int(line), method))
    result = scan(str(root))
    assert not result["errors"] and not result["truncated"]
    actual = {(f["path"], f["line"], f["legacy"]) for f in result["findings"]
              if f["id"].startswith(("read:", "write:"))}
    logging = [f["path"] for f in result["findings"] if f["id"] == "symbol:logging"]
    inferred = {(f["path"], f["line"], f["legacy"]) for f in result["findings"]
                if f["id"].startswith(("read:", "write:")) and f.get("confidence") == "low"}
    tp = len(actual & expected)
    return {
        "tp": tp, "fp": len(actual - expected), "fn": len(expected - actual),
        "precision": round(tp / len(actual), 4) if actual else None,
        "recall": round(tp / len(expected), 4),
        "missed": sorted(expected - actual), "unexpected": sorted(actual - expected),
        "name_inferred_tp": len(inferred & expected),
        "logging": len(logging), "logging_files": len(set(logging)),
        "findings": len(result["findings"]),
    }


@pytest.mark.skipif(os.environ.get("BT11_RUN_CORPUS") != "1", reason="opt-in source download")
@pytest.mark.parametrize("repo", PROJECTS)
def test_public_projects(repo, tmp_path):
    spec = PROJECTS[repo]
    base = os.environ.get("BT11_CORPUS_DIR")
    root = Path(base or tmp_path) / repo.split("/")[1]
    if not base:
        fetch(repo, spec["sha"], root)
    count = verify_sources(root, spec["sha"])
    metrics = score(root, spec)
    print(repo, count, metrics)
    assert metrics["logging"] == metrics["logging_files"]
    assert metrics["recall"] >= 0.9
    assert metrics["precision"] >= 0.9
    if repo.endswith("/bittensor-subnet-template"):
        assert ("template/base/validator.py", 272, "set_weights") not in metrics["missed"]

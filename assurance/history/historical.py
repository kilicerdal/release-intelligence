"""Verify original TypeScript excerpts and their focused Chromium results."""

import hashlib
import subprocess
from pathlib import Path

from .gitstore import git, resolve
from .probe import decode

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[1]
DATA = ROOT / "evaluation/v10/history"
PINS = {
    DATA
    / "protocol.json": "4d795073b1a419bfe8a126f3634e8bb397df364e4cea178fd28de709b1f6617e",
    DATA
    / "observed.json": "ad7e55a290b5f116087599f5e78f69345e8652b5e2191457f7f552628a275c7a",
    DATA
    / "source/LICENSE": "e14296e8658a61e52133165d0915197ac584097aea8c5eae5dfc82caba5c23be",
    BASE
    / "browser.cjs": "9503b582ee1100a9ae1662f6e01912d63e42330302b0fe28766d19db3d91b8df",
}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def compare_source(repository, check, part):
    """Check an optional existing Git clone. No fetch, checkout or source execution."""
    path = part["path"]
    commit = check["commit"]
    if "controlParent" in check and (
        resolve(repository, commit + "^1") != check["controlParent"]
        or git(
            repository,
            "diff",
            "--no-ext-diff",
            "--no-textconv",
            "--name-only",
            check["controlParent"],
            commit,
            "--",
            path,
        )
    ):
        raise ValueError("Control changed the selected source")
    full = git(repository, "show", commit + ":" + path)
    excerpt = b"".join(full.splitlines(keepends=True)[part["first"] - 1 : part["last"]])
    if digest(full) != part["fileSHA256"] or digest(excerpt) != part["sourceSHA256"]:
        raise ValueError("Historical Git source differs")


def score(protocol, rows):
    result = {
        "repo": protocol["repo"],
        "cases": [],
        "falseApprovals": 0,
        "falseRejections": 0,
        "unresolved": 0,
    }
    if len(rows) != sum(len(case["checks"]) for case in protocol["cases"]):
        raise ValueError("Unexpected number of historical outcomes")
    rows = iter(rows)
    for case in protocol["cases"]:
        current = {k: case[k] for k in ("id", "title", "requirement", "path")}
        current["checks"] = []
        for check in case["checks"]:
            row = next(rows)
            if row["id"] != case["id"] or row["commit"] != check["commit"]:
                raise ValueError("Receipt points to the wrong revision or case")
            if row["status"] not in ("PASS", "BLOCK"):
                result["unresolved"] += 1
            elif row["status"] != check["expected"]:
                result[
                    "falseApprovals" if row["status"] == "PASS" else "falseRejections"
                ] += 1
            current["checks"].append(
                {
                    "role": check["role"],
                    "commit": row["commit"],
                    "status": row["status"],
                    "observation": row["observation"],
                    "original": row["original"],
                }
            )
        result["cases"].append(current)
    return result


def run(*, live=False, repository=None):
    for path, expected in PINS.items():
        if path.is_symlink() or digest(path.read_bytes()) != expected:
            raise ValueError(f"Changed historical input {path.name}")
    protocol = decode((DATA / "protocol.json").read_bytes())
    for case in protocol["cases"]:
        if (
            repository
            and resolve(repository, case["checks"][1]["commit"] + "^1")
            != case["checks"][0]["commit"]
        ):
            raise ValueError("Incorrect historical parent")
        for check in case["checks"]:
            for part in check["excerpts"]:
                path = DATA / "source" / part["source"]
                if (
                    path.is_symlink()
                    or digest(path.read_bytes()) != part["sourceSHA256"]
                ):
                    raise ValueError(
                        "Archived TypeScript differs from the pinned source"
                    )
                if repository:
                    compare_source(repository, check, part)
    saved = decode((DATA / "observed.json").read_bytes())
    if live:
        actual = decode(
            subprocess.run(
                ["node", BASE / "browser.cjs"],
                cwd=ROOT,
                check=True,
                stdout=subprocess.PIPE,
                timeout=65,
            ).stdout
        )
        if actual != saved:
            raise ValueError("Chromium no longer reproduces the recorded outcomes")
    return score(protocol, saved)

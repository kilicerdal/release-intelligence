"""Capture a bounded comparison of explicitly named Git objects, without checkout."""

import json
import os
import re
import subprocess
import tempfile
from itertools import permutations
from pathlib import Path

from assurance.intake.evidence import MAX_XML, inventory, paths
from assurance.research.collect import encode
from scripts.library import execute

from . import DATA
from .packet import MAX_RESULTS

MAX_SIZE = 4_000_000


def environment():
    return {
        **{k: v for k, v in os.environ.items() if not k.startswith("GIT_")},
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_NO_LAZY_FETCH": "1",
        "GIT_NO_REPLACE_OBJECTS": "1",
        "GIT_TERMINAL_PROMPT": "0",
        "GIT_ALLOW_PROTOCOL": "",
    }


def git(*args):
    result = subprocess.run(
        ["git", "--no-optional-locks", "-c", "core.fsmonitor=false", *args],
        check=True,
        capture_output=True,
        timeout=20,
        env=environment(),
    )
    return result.stdout.decode("utf-8")


def revision(ref):
    if not re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_./~^+-]{0,119}", ref):
        raise ValueError("Supply an explicit local branch, tag or commit")
    oid = git("rev-parse", "--verify", "--end-of-options", ref + "^{commit}").strip()
    if not re.fullmatch("[a-f0-9]{40}|[a-f0-9]{64}", oid):
        raise ValueError("Unexpected revision")
    return oid


def compare(a, b, patches):
    options = [
        "diff",
        "--no-ext-diff",
        "--no-textconv",
        "--no-renames",
        "--no-color",
        "--ignore-submodules=none",
    ]
    changes = git(*options, "--numstat", "-z", a, b, "--").split("\0")[:-1]
    if len(changes) > 200:
        raise ValueError("Limit each comparison to 200 paths")
    files = []
    budget = 300_000
    for record in changes:
        plus, minus, path = record.split("\t", 2)
        paths([path])
        if len(path) > 200 or not re.fullmatch(r"[\w.-][\w ./@+-]*", path, re.ASCII):
            raise ValueError("Unsupported evidence path")
        binary = plus == "-"
        detail = ""
        if patches and not binary:
            with subprocess.Popen(
                [
                    "git",
                    "--no-optional-locks",
                    "-c",
                    "core.fsmonitor=false",
                    *options,
                    "--no-prefix",
                    "-U2",
                    a,
                    b,
                    "--",
                    ":(literal)" + path,
                ],
                env=environment(),
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
            ) as proc:
                chunk = proc.stdout.read(budget + 1)
                if len(chunk) > budget:
                    proc.kill()
                    proc.wait()
                    raise ValueError(
                        "Patch limit exceeded. Retry without --include-patch."
                    )
                if proc.wait(timeout=15):
                    raise ValueError("Unable to read patch")
                detail = chunk.decode("utf-8")
                budget -= len(chunk)
        files.append(
            {
                "path": path,
                "added": None if binary else int(plus),
                "removed": None if binary else int(minus),
                "patch": detail,
            }
        )
    return {"base": a, "head": b, "files": files}


def snapshot(name, refs, reports, patches=False):
    if (
        not re.fullmatch(r"[a-zA-Z0-9_-]+/[a-zA-Z0-9_-][a-zA-Z0-9_.-]*", name)
        or len(name) > 150
        or not 2 <= len(refs) <= 6
    ):
        raise ValueError("Use owner/project and two to six distinct local revisions")
    commits = {ref: revision(ref) for ref in refs}
    if len(set(commits.values())) != len(refs):
        raise ValueError("Use distinct commits")
    tests = {}
    for ref, source in reports:
        if ref not in commits or ref in tests:
            raise ValueError("Bind each report to one selected revision")
        path = Path(source)
        if not path.is_file() or path.is_symlink() or path.stat().st_size > MAX_XML:
            raise ValueError("Expected a regular JUnit file under 256 KB")
        tests[ref] = inventory(path.read_text(), max_cases=MAX_RESULTS)
    revisions = [
        {"name": ref, "id": oid, "tests": tests.get(ref, {})}
        for ref, oid in commits.items()
    ]
    pairs = []
    data = {
        "schema": "ri-project-1",
        "repo": name,
        "revisions": revisions,
        "pairs": pairs,
    }
    for left, right in permutations(commits.values(), 2):
        pairs.append(compare(left, right, patches))
        if len(encode(data)) > MAX_SIZE:
            raise ValueError("Project exceeds 4 MB. Reduce revisions or omit patches.")
    return data


def onboard(args):
    data = snapshot(args.name, args.ref, args.junit, args.include_patch)
    folder = Path(".local")
    if folder.is_symlink():
        raise ValueError("Use a regular output directory")
    folder.mkdir(mode=0o700, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        dir=folder, prefix="project-", suffix=".json", delete=False
    ) as stream:
        stream.write(encode(data))
    return {
        "output": str(folder / Path(stream.name).name),
        "revisions": len(data["revisions"]),
        "comparisons": len(data["pairs"]),
        "patches": args.include_patch,
        "scope": "Local only. Review names and source before sharing. Report origin unverified.",
    }


def library():
    """Make the example through real Java runs and the same Git importer."""
    here = Path.cwd()
    with tempfile.TemporaryDirectory(prefix="library-") as folder:
        root = Path(folder)
        runs = execute(root, True)
        try:
            os.chdir(root)
            reports = []
            for label, run in runs.items():
                path = root / (label + ".xml")
                path.write_text(run["packet"]["report"])
                git("tag", label, run["packet"]["revision"])
                reports.append((label, path))
            git("tag", "baseline", "HEAD~2")
            return snapshot(
                "example/library", ["baseline", "defective", "repair"], reports, True
            )
        finally:
            os.chdir(here)


def verify_library():
    current = library()
    saved = json.loads((DATA / "library.json").read_bytes())

    # Commit identities may differ on a SHA-256 Git installation.
    def normalized(data):
        source = json.dumps(data, sort_keys=True)
        for row in data["revisions"]:
            source = source.replace(row["id"], row["name"])
        return source

    if normalized(saved) != normalized(current):
        raise ValueError("Java revision evidence changed")
    print("3 library revisions and 6 directional Git comparisons verified")

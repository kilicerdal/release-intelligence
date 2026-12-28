"""Read an explicit first-parent Git range without checkout, staging or hooks."""

import os
import re
import subprocess
from pathlib import Path

MAX_FILE = 256_000
MAX_COMMITS = 1000
IDENTITY = "Release Lab <replay@example.invalid>"


def git(repo, *args, data=None):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(
        GIT_CONFIG_GLOBAL=os.devnull,
        GIT_CONFIG_NOSYSTEM="1",
        GIT_NO_REPLACE_OBJECTS="1",
        GIT_NO_LAZY_FETCH="1",
        GIT_TERMINAL_PROMPT="0",
        GIT_ALLOW_PROTOCOL="",
        GIT_AUTHOR_NAME="Release Lab",
        GIT_AUTHOR_EMAIL="replay@example.invalid",
        GIT_COMMITTER_NAME="Release Lab",
        GIT_COMMITTER_EMAIL="replay@example.invalid",
        GIT_AUTHOR_DATE="2024-01-01T00:00:00Z",
        GIT_COMMITTER_DATE="2024-01-01T00:00:00Z",
        LC_ALL="C",
    )
    proc = subprocess.run(
        [
            "git",
            "--no-optional-locks",
            "-c",
            "core.hooksPath=" + os.devnull,
            "-c",
            "core.fsmonitor=false",
            "-c",
            "core.autocrlf=false",
            "-C",
            os.fspath(repo),
            *args,
        ],
        env=env,
        timeout=20,
        check=False,
        input=data,
        capture_output=True,
    )
    if proc.returncode:
        raise ValueError(
            f"Git {args[0]} failed. Check the local history and revision names."
        )
    return proc.stdout


def resolve(repo, ref):
    if (
        not isinstance(ref, str)
        or len(ref) > 200
        or not re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_./^~-]*", ref)
    ):
        raise ValueError("Expected a local revision name or commit ID")
    return (
        git(repo, "rev-parse", "--verify", "--end-of-options", ref + "^{commit}")
        .decode()
        .strip()
    )


def history(repo, good, bad):
    if git(repo, "rev-parse", "--show-prefix").strip():
        raise ValueError("Choose a repository root")
    start, end = resolve(repo, good), resolve(repo, bad)
    ids = (
        git(
            repo,
            "rev-list",
            "--first-parent",
            "--reverse",
            f"--max-count={MAX_COMMITS}",
            start + ".." + end,
        )
        .decode()
        .splitlines()
    )
    if len(ids) >= MAX_COMMITS or not ids or resolve(repo, ids[0] + "^1") != start:
        raise ValueError("Select 2–1,000 commits on one first-parent path")
    return [start, *ids]


def snapshots(repo, ids, path):
    """Use object metadata before reading content, and never open a working tree path."""
    requests = "".join(f"{commit}:{path}\n" for commit in ids).encode()
    info = git(repo, "cat-file", "--batch-check", data=requests).splitlines()
    if len(info) != len(ids):
        raise ValueError("Incomplete Git inventory")
    selected = []
    sizes = {}
    for details in info:
        tokens = details.split()
        valid = (
            len(tokens) == 3 and tokens[1] == b"blob" and 0 < int(tokens[2]) <= MAX_FILE
        )
        if valid:
            sizes[tokens[0]] = int(tokens[2])
        selected.append(tokens[0] if valid else None)
    unique = list(sizes)
    if sum(sizes.values()) > 16_000_000:
        raise ValueError("Reduce the history range or choose a smaller input")
    blobs = {}
    if unique:
        body = git(repo, "cat-file", "--batch", data=b"\n".join(unique) + b"\n")
        pos = 0
        for oid in unique:
            end = body.index(b"\n", pos)
            actual, kind, length = body[pos:end].split()
            pos = end + 1
            if (actual, kind) != (oid, b"blob") or int(length) > MAX_FILE:
                raise ValueError("Unexpected Git object")
            blobs[oid] = body[pos : pos + int(length)]
            pos += int(length)
            if body[pos : pos + 1] != b"\n":
                raise ValueError("Incomplete Git blob")
            pos += 1
    return [blobs.get(oid) for oid in selected]


def build(repo, records):
    """Create deterministic commits in an empty disposable repository only."""
    repo = Path(repo)
    repo.mkdir()
    git(
        repo,
        "init",
        "--quiet",
        "--bare",
        "--template=",
        "--object-format=sha1",
        "--initial-branch=main",
    )
    stream = bytearray()
    for i, (branch, parent, changes) in enumerate(records, 1):
        title = f"Revision {i} on {branch}"
        stream.extend(
            (
                f"commit refs/heads/{branch}\nmark :{i}\ncommitter {IDENTITY} {1704067200 + i} +0000\ndata {len(title)}\n{title}\n"
            ).encode()
        )
        if parent:
            stream.extend(f"from :{parent}\n".encode())
        for path, content in sorted(changes.items()):
            if not re.fullmatch(r"[a-zA-Z0-9_./-]+", path):
                raise ValueError("Invalid fixture path")
            stream.extend(f"M 100644 inline {path}\ndata {len(content)}\n".encode())
            stream.extend(content + b"\n")
        stream.extend(b"\n")
    stream.extend(b"done\n")
    git(repo, "fast-import", "--quiet", "--done", data=bytes(stream))
    return repo

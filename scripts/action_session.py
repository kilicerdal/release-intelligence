"""One fresh report per PR job. No consumer packages run during preparation."""

import hashlib
import json
import os
import re
import secrets
import stat
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.pr_context import checkout

IDENTITY = (
    "GITHUB_REPOSITORY",
    "GITHUB_WORKFLOW_REF",
    "GITHUB_RUN_ID",
    "GITHUB_RUN_ATTEMPT",
    "GITHUB_JOB",
    "GITHUB_SHA",
    "RI_BASE",
    "RI_HEAD",
    "RI_POLICY",
    "RI_SUITE",
)


def temp_root(env):
    root = Path(env["RUNNER_TEMP"]).resolve(strict=True)
    if root.is_relative_to(Path.cwd()) or any(c in str(root) for c in "\r\n"):
        raise ValueError("Use the job temporary directory outside the checkout")
    return root


def binding(env, directory):
    for key in ("GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT"):
        if not re.fullmatch("[1-9][0-9]{0,19}", env[key]):
            raise ValueError("Invalid run identity")
    if any(not env[key] for key in IDENTITY):
        raise ValueError("Missing attempt identity")
    info = directory.stat()
    identity = [env[key] for key in IDENTITY] + [
        str(Path.cwd()),
        directory.name,
        info.st_dev,
        info.st_ino,
    ]
    return hashlib.sha256(json.dumps(identity).encode()).digest()


def prepare(env):
    if (
        env["RI_PHASE"] != "prepare"
        or env.get("RI_JUNIT")
        or env.get("RI_RUNNER_OUTCOME")
    ):
        raise ValueError("Unexpected test results during preparation")
    checkout(env)
    directory = temp_root(env) / ("ri-junit-" + secrets.token_hex(16))
    directory.mkdir(mode=0o700)
    marker = directory / "pending"
    with marker.open("xb") as stream:
        stream.write(binding(env, directory))
    with Path(env["GITHUB_OUTPUT"]).open("a") as stream:
        print("junit=" + str(directory / "result.xml"), file=stream)


def read_once(path, limit, earliest=0):
    """Reject aliases, special files, stale copies and writes during a read."""
    with os.fdopen(
        os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb"
    ) as stream:
        before = os.fstat(stream.fileno())
        if (
            not stat.S_ISREG(before.st_mode)
            or before.st_nlink != 1
            or before.st_mtime_ns < earliest
            or not 0 < before.st_size <= limit
        ):
            raise ValueError("Expected a fresh regular file")
        data = stream.read(limit + 1)
        after = path.lstat()
        if (
            not os.path.samestat(before, after)
            or before.st_mtime_ns != after.st_mtime_ns
            or before.st_ctime_ns != after.st_ctime_ns
            or before.st_size != len(data)
        ):
            raise ValueError("File changed while reading")
        return data, before.st_mtime_ns


@contextmanager
def claim(env):
    """Consume the marker before parsing anything, including failed results."""
    path = Path(env["RI_JUNIT"])
    folder = path.parent
    if (
        env["RI_PHASE"] != "review"
        or path.name != "result.xml"
        or not re.fullmatch(r"ri-junit-[a-f0-9]{32}", folder.name)
        or folder.parent != temp_root(env)
        or folder.is_symlink()
    ):
        raise ValueError("Expected the preparation output of this job")
    marker = folder / "pending"
    expected = binding(env, folder)
    actual, created = read_once(marker, len(expected))
    if actual != expected:
        raise ValueError("The report belongs to another execution")
    marker.unlink()  # Only one reviewer can consume this attempt.
    try:
        yield path, created
    finally:
        # Leave any unrelated contents for normal runner cleanup.
        if not folder.is_symlink() and binding(env, folder) == expected:
            if not path.is_dir():
                path.unlink(missing_ok=True)
            if not any(folder.iterdir()):
                folder.rmdir()


if __name__ == "__main__":
    try:
        prepare(os.environ)
    except (KeyError, TypeError, OSError, ValueError, subprocess.SubprocessError):
        raise SystemExit("Unable to prepare the pull request report.") from None

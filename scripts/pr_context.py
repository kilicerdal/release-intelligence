"""Read a two-parent GitHub pull request checkout without fetching any objects."""

import os
import re
import subprocess
from dataclasses import dataclass


def git(*args):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(
        GIT_CONFIG_GLOBAL=os.devnull,
        GIT_CONFIG_NOSYSTEM="1",
        GIT_NO_LAZY_FETCH="1",
        GIT_NO_REPLACE_OBJECTS="1",
        GIT_ALLOW_PROTOCOL="",
        GIT_TERMINAL_PROMPT="0",
    )
    return subprocess.run(
        ["git", "--no-optional-locks", "-c", "core.fsmonitor=false", *args],
        capture_output=True,
        check=True,
        timeout=20,
        env=env,
    ).stdout


@dataclass(frozen=True)
class Comparison:
    base: str
    head: str
    tested: str
    changed: list[str]


def checkout(env):
    base, head, tested = (env[key] for key in ("RI_BASE", "RI_HEAD", "GITHUB_SHA"))
    if (
        env["GITHUB_EVENT_NAME"] != "pull_request"
        or len({base, head, tested}) != 3
        or not all(re.fullmatch("[0-9a-f]{40}", v) for v in (base, head, tested))
        or git("show", "-s", "--format=%H %P", "HEAD").decode().split()
        != [tested, base, head]
    ):
        raise ValueError("Expected the exact PR merge commit and both parents")
    # Avoid a rename hiding the deletion of a covered file.
    data = git(
        "diff",
        "--name-only",
        "-z",
        "--no-renames",
        "--no-ext-diff",
        "--no-textconv",
        "--ignore-submodules=none",
        base,
        tested,
        "--",
    )
    changed = data.decode().split("\0")[:-1]
    if not 1 <= len(changed) <= 200:
        raise ValueError("Expected between 1 and 200 changed paths")
    return Comparison(base, head, tested, changed)

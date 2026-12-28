"""Build a real two-commit pull request fixture only in a disposable checkout."""

import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def demo_commits(folder, issue=""):
    if (
        folder.resolve() == ROOT
        or (folder / ".git").exists()
        or (folder / ".git").is_symlink()
    ):
        raise ValueError("The demo requires a new temporary Git repository")
    stamp = "2025-01-01T00:00:00Z"

    def git(*args):
        return subprocess.run(
            ["git", "-c", f"core.hooksPath={os.devnull}", *args],
            cwd=folder,
            check=True,
            capture_output=True,
            timeout=10,
            text=True,
            env={
                "PATH": os.environ.get("PATH", os.defpath),
                "GIT_CONFIG_GLOBAL": os.devnull,
                "GIT_CONFIG_NOSYSTEM": "1",
                "GIT_AUTHOR_DATE": stamp,
                "GIT_COMMITTER_DATE": stamp,
                "GIT_AUTHOR_NAME": "Demo",
                "GIT_COMMITTER_NAME": "Demo",
                "GIT_AUTHOR_EMAIL": "fixture@example.invalid",
                "GIT_COMMITTER_EMAIL": "fixture@example.invalid",
            },
        ).stdout.strip()

    git("init", "--quiet", "--template=", "--object-format=sha1")
    path = folder / "bank/settlement.py"
    path.parent.mkdir()
    previous = folder / "demo/settlement.before"
    previous.parent.mkdir()
    previous.write_bytes((ROOT / "demo/settlement.before").read_bytes())
    target = (ROOT / "bank/settlement.py").read_bytes()
    path.write_bytes(
        target
        if issue == "unrelated"
        else previous.read_bytes() + (b"\n" if issue == "wrong_base" else b"")
    )
    git("add", "--", "bank", "demo")
    git("commit", "--quiet", "-m", "Stable payment key")
    base = git("rev-parse", "HEAD")
    if issue == "removed":
        path.rename(folder / "bank/other.py")
    elif issue == "link":
        path.rename(folder / "moved")
        path.symlink_to("../demo/settlement.before")
    else:
        path.write_bytes(target + (b"\n" if issue == "wrong_provider" else b""))
    if issue in ("unrelated", "extra"):
        (folder / "demo/extra.txt").write_text("Different file")
    git("add", "--", "bank", "demo")
    git("commit", "--quiet", "-m", "Candidate change")
    head = git("rev-parse", "HEAD")
    if issue == "stale_checkout":
        git("checkout", "--quiet", "--detach", base)
    return base, head

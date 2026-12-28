"""Rehearse first publication using two private, local-only Git directories."""

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from . import clean_install, documentation, package_release, scorecard
from . import verification_contract as contract

ROOT = package_release.ROOT


def require(ok, label):
    if not ok:
        raise ValueError(label)


def git(root, env, *args):
    return subprocess.run(
        ["git", "-c", "core.hooksPath=" + os.devnull, *args],
        cwd=root,
        env=env,
        capture_output=True,
        check=True,
        timeout=120,
    ).stdout


def check_tree(work, env, files, modes):
    paths = set(git(work, env, "ls-files", "-z").decode().split("\0")) - {""}
    require(paths == set(files), "Clone inventory differs")
    for name in paths:
        p = work / name
        require(
            not p.is_symlink() and p.is_file() and p.read_bytes() == files[name],
            "Checkout bytes differ: " + name,
        )
        require(
            bool(p.stat().st_mode & 0o100) == bool(modes[name] & 0o100),
            "Checkout mode differs: " + name,
        )
    require(
        not git(work, env, "status", "--porcelain", "--untracked-files=normal"),
        "Dirty disposable checkout",
    )


def clone(base, env, files, modes):
    """Create a temporary synthetic commit without consulting the user's Git settings."""
    seed = base / "seed"
    work = base / "Release Intelligence"
    seed.mkdir()
    git(seed, env, "init", "-q", "--initial-branch=main")
    for name, data in files.items():
        target = seed / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        target.chmod(modes[name] & 0o777)
    git(seed, env, "add", "--force", "--all")
    git(
        seed,
        env,
        "-c",
        "user.name=Local fixture",
        "-c",
        "user.email=fixture@example.invalid",
        "commit",
        "-q",
        "-m",
        "Temporary release rehearsal",
    )
    git(
        base,
        env,
        "clone",
        "--quiet",
        "--no-local",
        "--config",
        "core.autocrlf=true",
        str(seed),
        str(work),
    )
    require(
        git(seed, env, "rev-parse", "HEAD") == git(work, env, "rev-parse", "HEAD"),
        "Different revision",
    )
    require(
        git(work, env, "config", "--get", "core.autocrlf").strip() == b"true",
        "Expected autocrlf checkout",
    )
    check_tree(work, env, files, modes)
    return work


def rehearsal(archive, full):
    # Build the commit only from this checkout after verifying every archived byte.
    files, modes = package_release.candidate(preview=True)
    digest = package_release.verify_package(files, modes, archive)
    documentation.setup(files["README.md"].decode(), files)
    completed = []
    with tempfile.TemporaryDirectory(prefix="ri-clone-", dir="/tmp") as tmp:
        base = Path(tmp).resolve()
        env = clean_install.clean_env(base)
        env.update(
            GIT_CONFIG_NOSYSTEM="1",
            GIT_CONFIG_GLOBAL=os.devnull,
            GIT_TERMINAL_PROMPT="0",
            GIT_ALLOW_PROTOCOL="file",
            GIT_ATTR_NOSYSTEM="1",
        )
        work = clone(base, env, files, modes)

        def run(label, *args, timeout=600):
            print("Checking", label, file=sys.stderr, flush=True)
            subprocess.run(
                args, cwd=work, env=env, check=True, stdout=sys.stderr, timeout=timeout
            )
            completed.append(label)

        py = ".venv/bin/python"
        run(
            "recount",
            sys.executable,
            "-I",
            "-S",
            "scripts/check_executions.py",
            str(scorecard.CASES),
            str(scorecard.RELATIVE),
        )
        run("launcher", "chmod", "u+x", "./ri")
        run("venv", sys.executable, "-m", "venv", ".venv")
        run("python", py, "-m", "pip", "install", "-r", "requirements.txt")
        run("node", "npm", "ci", "--no-audit", "--no-fund")
        run("dependencies", py, "-m", "pip", "check")
        run("doctor", "./ri", "doctor", "--check", "--isolated")
        run(
            "index",
            py,
            "-m",
            "scripts.package_release",
            "--staged",
            "--verify",
            str(archive.resolve()),
        )
        run("sample", py, "-m", "scripts.check_review", "evaluation/v12.4/review.json")
        run("quick", "sh", "verify.sh", "quick")
        run("production", "npm", "run", "build")
        if full:
            # Only reuse the locally installed toolchain. The two Python environments,
            # npm dependencies, Git metadata, browser directory and services are new.
            tools = ROOT / ".local/tools"
            if tools.is_dir():
                (work / ".local/tools").symlink_to(tools, target_is_directory=True)
            run("bridge", py, "-m", "venv", ".local/bridge")
            run(
                "mcp",
                ".local/bridge/bin/python",
                "-m",
                "pip",
                "install",
                "-r",
                "requirements-mcp.txt",
            )
            run(
                "browsers",
                "npx",
                "playwright",
                "install",
                "chromium",
                "firefox",
                "webkit",
                "--only-shell",
            )
            run("complete-doctor", "./ri", "doctor", "--check", "--full", "--isolated")
            run("full", "sh", "verify.sh", "full", timeout=1800)
        check_tree(work, env, files, modes)
        results = {}
        for p in (work / ".local/verification").glob("*/summary.json"):
            mode = json.loads(p.read_bytes())["mode"]
            require(mode not in results, "Repeated verification")
            checked = contract.inspect_results(p.parent, mode)
            results[mode] = contract.public_run(checked, mode)
        require(
            set(results) == ({"quick", "full"} if full else {"quick"}),
            "Missing verification run",
        )
        if full:
            scorecard.verify(
                files["README.md"].decode(),
                files[str(scorecard.RELATIVE)],
                results["full"],
            )
        report = {
            "archive_sha256": digest,
            "files": len(files),
            "autocrlf": True,
            "steps": completed,
            "runs": results,
            "scope": "Disposable local Git clone. No remote publication.",
        }
    require(not base.exists(), "Temporary clone remained")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument(
        "--full",
        action="store_true",
        help="Install browser and MCP dependencies, then run all stages with the local Java, Redis and PostgreSQL tools",
    )
    args = parser.parse_args()
    print(json.dumps(rehearsal(args.archive, args.full), indent=2))


if __name__ == "__main__":
    main()

"""Install trusted project dependencies in a fresh disposable checkout."""

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import zipfile
from contextlib import nullcontext
from pathlib import Path

from . import documentation
from . import package_release as package


def extract_without_modes(work, files, archive):
    """Model a ZIP reader that copies regular files and loses all execute bits."""
    with zipfile.ZipFile(archive) if archive else nullcontext() as source:
        for name, expected in files.items():
            body = source.read(package.RELEASE + "/" + name) if source else expected
            if body != expected:
                raise ValueError(f"Unexpected archive bytes: {name}")
            path = work / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(body)
            path.chmod(0o644)


def restore_launcher(work):
    launcher = work / "ri"
    if (
        launcher.is_symlink()
        or not launcher.is_file()
        or launcher.stat().st_mode & 0o111
    ):
        raise ValueError(
            "Expected an extracted regular launcher without execute permission"
        )
    subprocess.run(documentation.NATIVE[0].split(), cwd=work, check=True, timeout=10)
    if launcher.stat().st_mode & 0o777 != 0o744 or not os.access(launcher, os.X_OK):
        raise ValueError("Native setup did not restore owner execution")


def clean_env(folder):
    home = folder / "home"
    home.mkdir()
    return {
        "PATH": os.environ["PATH"],
        "HOME": str(home),
        "TMPDIR": str(folder),
        "XDG_CACHE_HOME": str(home / "cache"),
        "PIP_CONFIG_FILE": os.devnull,
        "PIP_NO_CACHE_DIR": "1",
        "PIP_DISABLE_PIP_VERSION_CHECK": "1",
        "npm_config_userconfig": str(home / "empty-npmrc"),
        "npm_config_cache": str(home / "npm"),
        "PLAYWRIGHT_BROWSERS_PATH": str(home / "browsers"),
        "NEXT_TELEMETRY_DISABLED": "1",
        "LANG": "en_US.UTF-8",
    }


def rehearse(archive=None):
    # Only install the tree just inspected in this checkout. Never run supplied ZIP code.
    files, modes = package.candidate(preview=True)
    documentation.setup(files["README.md"].decode(), files)
    digest = package.verify_package(files, modes, archive) if archive else None
    with tempfile.TemporaryDirectory(prefix="ri-install-", dir="/tmp") as base:
        home = Path(base).resolve()
        work = home / "Release Intelligence"
        env = clean_env(home)
        extract_without_modes(work, files, archive)
        restore_launcher(work)
        assert not Path(env["npm_config_cache"]).exists()
        completed = ["restore-owner-execute"]
        py = ".venv/bin/python"
        for step, command in [
            ("venv", [sys.executable, "-m", "venv", ".venv"]),
            (
                "python",
                [
                    py,
                    "-m",
                    "pip",
                    "install",
                    "--no-cache-dir",
                    "--index-url",
                    "https://pypi.org/simple",
                    "-r",
                    "requirements.txt",
                ],
            ),
            (
                "node",
                [
                    "npm",
                    "ci",
                    "--no-audit",
                    "--no-fund",
                    "--prefer-online",
                    "--registry=https://registry.npmjs.org",
                ],
            ),
            ("dependencies", [py, "-m", "pip", "check"]),
            ("doctor", ["./ri", "doctor", "--check", "--isolated"]),
            ("quick", ["sh", "verify.sh", "quick"]),
            ("production", ["npm", "run", "build"]),
        ]:
            print("Checking", step, file=sys.stderr, flush=True)
            subprocess.run(
                command, cwd=work, env=env, check=True, stdout=sys.stderr, timeout=600
            )
            completed.append(step)
        (summary,) = list((work / ".local/verification").glob("*/summary.json"))
        result = json.loads(summary.read_bytes())
        if not result["passed"] or result["mode"] != "quick":
            raise ValueError("Quick verification did not complete")
        return {
            "archive": digest,
            "launcher": {"extracted": "0644", "restored": "0744"},
            "steps": completed,
            "scope": "Fresh native Python and Node installation and production build. Host Python, Node, npm and Git required. No browser or database service started.",
            "manifests": {
                name: hashlib.sha256(files[name]).hexdigest()
                for name in ["requirements.txt", "package.json", "package-lock.json"]
            },
            "tests": result["checks"]["pytest"]["counts"],
        }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--archive",
        type=Path,
        help="Also require an exact match with this ZIP before installation.",
    )
    print(json.dumps(rehearse(parser.parse_args().archive), indent=2))

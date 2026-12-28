"""Compare two fixed revisions in disposable production builds, or check the saved observations."""

import argparse
import io
import json
import subprocess
import tarfile
import tempfile
from pathlib import Path

from scripts.verify import ROOT, Verification, firefox_environment

REVISIONS = (
    ("c79cb2e3847bd34afce4d8a321702ca172204c31", 52311952105),
    ("3f73483ae43191405e52d02d147801b90c01fccb", 52316491783),
)
RECORD = ROOT / "evaluation/launch/webkit.json"


def check(rows):
    for index, (commit, run) in enumerate(REVISIONS):
        expected = [
            {
                "engine": engine,
                "page": page,
                "enabledBeforeScripts": index == 0,
                "afterScripts": "passed",
            }
            for engine in ("chromium", "firefox", "webkit")
            for page in ("reviews", "intake")
        ]
        if rows[index] != {"revision": commit, "workflow": run, "samples": expected}:
            raise ValueError(f"Reproduction differs for {commit}")
    if len(rows) != 2:
        raise ValueError("Unexpected revision")


def build(commit):
    # Read known snapshots only. Never switch the user's branch or run a supplied ref.
    if commit not in {ref for ref, _ in REVISIONS}:
        raise ValueError("Unknown revision")
    raw = subprocess.check_output(
        ["git", "--no-replace-objects", "archive", "--format=tar", commit], cwd=ROOT
    )
    with tempfile.TemporaryDirectory(dir="/tmp", prefix="ri-history-") as folder:
        work = Path(folder).resolve()
        with tarfile.open(fileobj=io.BytesIO(raw)) as archive:
            archive.extractall(work, filter="data")
        local = work / ".local"
        local.mkdir()
        for path in (".venv", "node_modules", ".local/tools", ".local/bridge"):
            if (ROOT / path).is_dir():
                (work / path).symlink_to(ROOT / path, target_is_directory=True)
        run = Verification(work, local, "full")
        with run.servers():
            run.step("seed", "sh", "scripts/demo.sh")
            run.env.update(firefox_environment(local))
            return json.loads(
                subprocess.check_output(
                    ["node", str(ROOT / "scripts/replay_webkit.cjs")],
                    cwd=work,
                    env=run.env,
                    timeout=160,
                )
            )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--run",
        action="store_true",
        help="Rebuild the two commits from local Git history.",
    )
    parser.add_argument(
        "--out", type=Path, help="Write new observations to an unused path."
    )
    args = parser.parse_args()
    if args.out and not args.run:
        parser.error("--out requires --run")
    if args.run:
        rows = [
            {"revision": rev, "workflow": run, "samples": build(rev)}
            for rev, run in REVISIONS
        ]
        check(rows)
        if args.out:
            with args.out.open("x") as handle:
                json.dump(rows, handle, indent=2)
                handle.write("\n")
        elif json.loads(RECORD.read_bytes()) != rows:
            raise ValueError("Recorded replay differs")
    else:
        check(json.loads(RECORD.read_bytes()))
    print(
        "Two revisions · two controls · three browser engines · 12 observations verified"
    )


if __name__ == "__main__":
    main()

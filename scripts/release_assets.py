"""Build an immutable local set of GitHub release attachments. Never tag or publish."""

import argparse
import tempfile
from pathlib import Path
from zipfile import ZipFile

from scripts import launch_bundle, review
from scripts.package_release import RELEASE, ROOT, checksum

TAG = RELEASE.removeprefix("Release-Intelligence-")
NOTES = ROOT / "docs" / "RELEASE15.md"
COPIES = {
    "Start.html": RELEASE + ".html",
    "Case-study.pdf": RELEASE + "-case-study.pdf",
    "Introduction.mp4": RELEASE + "-introduction.mp4",
    "Demonstration.mp4": RELEASE + "-demo.mp4",
    "Transcript.txt": RELEASE + "-transcript.txt",
    "Verification.md": "Verification.md",
    "Cases.json": "Cases.json",
    "Archive-results.json": "Archive-results.json",
    "check_executions.py": "check_executions.py",
}


def files():
    # Rebuild the expected archive from the tree and its retained test reports.
    # The browser rehearsal verifies the extracted offline copy before this export.
    launch_bundle.run(True)
    with ZipFile(launch_bundle.BUNDLE) as z:
        result = {out: z.read(RELEASE + "/" + src) for src, out in COPIES.items()}
    result[launch_bundle.BUNDLE.name] = launch_bundle.BUNDLE.read_bytes()
    result[review.ARCHIVE.name] = review.ARCHIVE.read_bytes()
    result["Release-notes.md"] = NOTES.read_bytes()
    result["SHA256SUMS"] = "".join(
        f"{checksum(body)}  {name}\n" for name, body in sorted(result.items())
    ).encode()
    return result


def verify_set(directory: Path, items):
    if (
        directory.is_symlink()
        or not directory.is_dir()
        or {p.name for p in directory.iterdir()} != set(items)
    ):
        raise ValueError("Unexpected release folder or attachment list")
    for name, body in items.items():
        path = directory / name
        if path.is_symlink() or not path.is_file() or path.read_bytes() != body:
            raise ValueError(f"Release asset mismatch: {name}")


def prepare(directory: Path, items):
    # Never overlay an earlier review, including a failed or interrupted export.
    if not directory.exists() and not directory.is_symlink():
        directory.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=directory.parent) as scratch:
            staging = Path(scratch) / "attachments"
            staging.mkdir()
            for name, body in items.items():
                if (
                    not name
                    or Path(name).name != name
                    or name in (".", "..")
                    or "\\" in name
                ):
                    raise ValueError("Invalid asset name")
                (staging / name).write_bytes(body)
            verify_set(staging, items)
            staging.rename(directory)
    verify_set(directory, items)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--build", action="store_true")
    group.add_argument("--check", action="store_true")
    args = parser.parse_args()
    items = files()
    fingerprint = checksum(items["SHA256SUMS"])
    directory = review.OUTPUT / TAG / fingerprint[:16]
    if args.build:
        prepare(directory, items)
    else:
        verify_set(directory, items)
    print(f"Local release draft · {TAG} · {len(items)} files · {directory}")
    print("SHA256SUMS ·", fingerprint)


if __name__ == "__main__":
    main()

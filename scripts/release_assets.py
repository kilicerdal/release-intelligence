"""Build an immutable local set of GitHub release attachments. Never tag or publish."""

import argparse
import re
import tempfile
from pathlib import Path
from zipfile import ZipFile

from scripts import documentation, launch_bundle, review
from scripts.package_release import RELEASE, checksum

TAG = RELEASE.removeprefix("Release-Intelligence-")
COPIES = {
    "Start.html": RELEASE + ".html",
    "Case-study.pdf": RELEASE + "-payment-case.pdf",
    "Release-review.pdf": RELEASE + "-publication.pdf",
    "Portfolio.pdf": RELEASE + "-portfolio.pdf",
    "Performance.json": "Performance.json",
    "Coverage.json": "Coverage.json",
    "Release-comparison.md": "Release-comparison.md",
    "Introduction.mp4": RELEASE + "-introduction.mp4",
    "Demonstration.mp4": RELEASE + "-demo.mp4",
    "Transcript.txt": RELEASE + "-transcript.txt",
    "Verification.md": "Verification.md",
    "Cases.json": "Cases.json",
    "Archive-results.json": "Archive-results.json",
    "check_executions.py": "check_executions.py",
}


def notes():
    """Use sibling filenames, so the exact same notes work after download."""
    return f"""# Release Intelligence {TAG}

**Would I ship my own build?** A passing test suite missed a one-cent error. During my own release, one warning failed to appear. Follow both investigations and decide what evidence you would require.

## Try the review

Save the attachments in one folder. Open the [interactive demo]({RELEASE}.html) in a browser. Choose **Review PR #9** to inspect the failed check, compare the two timings and find the one dependency proposal that changes under the stricter rule. The demo works offline. Links to original GitHub records require a connection.

- [Engineering portfolio]({COPIES["Portfolio.pdf"]}) · One page on the project and the decisions behind it.
- [Publication case study]({COPIES["Release-review.pdf"]}) · Two pages on the v15.0.0 release and the follow-up experiment.
- [WebKit payment brief]({COPIES["Case-study.pdf"]}) · One page on the simulator's first edit and three retries.
- [Introduction]({COPIES["Introduction.mp4"]}) · 30 seconds on the missing assertion.
- [Two-minute film]({COPIES["Demonstration.mp4"]}) and [transcript]({COPIES["Transcript.txt"]}) · The original v15.0.0 walkthrough.
- [Offline kit]({launch_bundle.BUNDLE.name}) · Extract it and open START-HERE.txt for the workshop and the source.

## Upgrading the GitHub Action

**Breaking change from v15.0.0.** Prepare a fresh destination before running tests, then review its JUnit output against the base inventory and the runner outcome. Keep the previous revision pinned until the migration is complete. Extract the [source ZIP]({RELEASE}.zip) and follow the guide in `examples/consumer/README.md`. The local example requires no hosted model or GitHub account.

## Verify the evidence

Read the [release comparison]({COPIES["Release-comparison.md"]}), inspect the [local demo measurements]({COPIES["Performance.json"]}) and check the scope of the [coverage report]({COPIES["Coverage.json"]}).

The [verification summary](Verification.md) separates the quick and full runs. Use the [checker](check_executions.py), [case inventory](Cases.json) and [run totals](Archive-results.json) with the original ZIP. From the directory containing all attachments, first verify [the checksums](SHA256SUMS), then recount with Python 3.11 or newer.

```sh
shasum -a 256 -c SHA256SUMS
python3 -I -S check_executions.py Cases.json Archive-results.json --archive {RELEASE}.zip
```

Erdal Kilic · Independent SDET project · MIT license. Customer cases use synthetic data. Historical GitHub records describe specific runs. A passing comparison cannot authorize a deployment.
""".encode()


def validate_links(items):
    """The release index must reach every sibling and only those siblings."""
    raw = items["Release-notes.md"].decode()
    targets = re.findall(r"\]\(([^)\n]+)\)", raw)
    if sorted(targets) != sorted(set(items) - {"Release-notes.md"}):
        raise ValueError("Release notes must link each sibling exactly once")
    documentation.validate_links(items)
    if not raw.startswith(f"# Release Intelligence {TAG}\n"):
        raise ValueError("Release notes version mismatch")


def files():
    # Rebuild the expected archive from the tree and its retained test reports.
    # The browser rehearsal verifies the extracted offline copy before this export.
    launch_bundle.run(True)
    with ZipFile(launch_bundle.BUNDLE) as z:
        result = {out: z.read(RELEASE + "/" + src) for src, out in COPIES.items()}
    result[launch_bundle.BUNDLE.name] = launch_bundle.BUNDLE.read_bytes()
    result[review.ARCHIVE.name] = review.ARCHIVE.read_bytes()
    result["Release-notes.md"] = notes()
    result["SHA256SUMS"] = "".join(
        f"{checksum(body)}  {name}\n" for name, body in sorted(result.items())
    ).encode()
    validate_links(result)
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
    if "Release-notes.md" in items:
        validate_links(
            {
                name: (directory / name).read_bytes() if name.endswith(".md") else b""
                for name in items
            }
        )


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

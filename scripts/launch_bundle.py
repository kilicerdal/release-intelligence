"""Prepare release assets locally. No publication, signing, remote access or staging."""

import argparse
import io
import tempfile
import zipfile
from pathlib import Path

from . import check_executions, kit_review, review, scorecard
from . import verification_contract as contract
from .package_release import RELEASE, ROOT, checksum

CARD = ROOT / scorecard.RELATIVE
BUNDLE = review.OUTPUT / (RELEASE + "-launch.zip")
FILES = {
    "LICENSE": "LICENSE",
    **kit_review.MIRRORS,
    "Cover.png": "showcase/social-v14.png",
    "Introduction.mp4": "showcase/Release-Intelligence-v13-intro.mp4",
    "Sample-review.json": "evaluation/v12.4/review.json",
    "Verification.json": scorecard.RELATIVE.as_posix(),
    "check_executions.py": "scripts/check_executions.py",
}
START = f"""Release Intelligence · Erdal Kilic · {RELEASE.removeprefix("Release-Intelligence-")}

Extract this folder before you start. Customer cases use synthetic data.
Public workflow records describe historical runs.

1. Open Start.html in a browser and take the five-part release challenge.
   Choose Review PR #9 to follow a failed check through the published release.
   Read Release-review.pdf for the two-page case study and the policy comparison.
   For a shorter introduction, choose the 60-second tour.
   Open Portfolio.pdf for the one-page engineering overview. Choose
   Engineering portfolio in the demo to compare three builds.
   Choose Replay the $900.00 payment bug to inspect WebKit.
   Explore the engineering evidence to review our own pull requests.
   Evaluate the AI reviewer to compare recorded replies.
   Open the evidence after any decision, then return to your review.
   Save the final report. Each answer points to its original observation.
   To revisit a printed reference, append its #evidence fragment to the
   address of Start.html in the browser.
   The offline tour uses recorded results and makes no database or model calls.
2. Watch Introduction.mp4 for a 30-second answer or read Introduction.txt.
   Demonstration.mp4 and Transcript.txt cover the two-minute v15.0.0 tour.
   Read Case-study.pdf for the one-page WebKit investigation.
3. Open LOAN-14-investigation.zip to inspect all three Java projects.
   Its guide explains how to reproduce all 30 builds locally.
4. Open Release-comparison.md to compare the releases. Performance.json
   records local measurements for the offline demo. Read Coverage.json
   for the scope and results of the coverage measurement.
   Read Verification.md for the results. Verification.json records the full
   inventory totals. Archive-results.json covers both full and quick runs.
   Inspect check_executions.py, then recount the anonymous records from this
   folder with Python 3.11 or newer. Leave the source ZIP intact.

   python3 -I -S check_executions.py Cases.json Archive-results.json --archive {RELEASE}.zip

5. Extract the source ZIP. From its root run the following command with the
   actual path to the sample if you moved either file.

   python3 -m scripts.check_review ../Sample-review.json

6. Follow docs/START_HERE.md in the extracted source to trace a decision
   back to the Java test and policy. README.md covers the database demo
   and the model studies.
   If extraction removed the executable permission from the trusted ri launcher,
   run this from the source root before using the native setup.

   chmod u+x ./ri

Verify the files from this folder with shasum -a 256 -c SHA256SUMS.
The manifest checks consistency. It does not prove who created a file.
This package records a local candidate. It does not authorize a deployment.
"""


def require(ok, message):
    if not ok:
        raise ValueError(message)


def card(full):
    return scorecard.encode(contract.public_run(full, "full"))


def headline(full):
    return scorecard.headline(contract.public_run(full, "full"))


def refresh(folder):
    # These files go inside the source ZIP. Its digest belongs in a separate
    # adjacent report, so refreshing either file never requires its own digest.
    full = contract.inspect_results(folder, "full")
    summary = card(full)
    cases = contract.execution_document({"full": folder}, summary)
    CARD.parent.mkdir(parents=True, exist_ok=True)
    CARD.write_bytes(summary)
    CARD.with_name(scorecard.CASES.name).write_bytes(cases)
    print(headline(full))


def transcript(markdown):
    sections = markdown.split("\n## ")[1:]
    require(
        len(sections) == 15
        and all(
            section.startswith(f"{i * 8 // 60:02}:{i * 8 % 60:02} · ")
            and section.partition("\n\n")[2].strip()
            for i, section in enumerate(sections)
        ),
        "Expected all fifteen film chapters in eight-second order",
    )
    return (
        "Release Intelligence · Silent film · 02:00\n\n"
        + "\n\n".join(s.strip() for s in sections)
        + "\n"
    ).encode()


def collect(archive, full, documents):
    source = archive.read_bytes()
    source_hash = checksum(source)
    require(
        documents[".json"]
        == contract.encoded(contract.decode_json(documents[".json"])),
        "Noncanonical public report",
    )
    require(
        contract.decode_json(documents[".json"])["archive_sha256"] == source_hash,
        "Report refers to a different source",
    )
    check_executions.verify(documents[".cases"], documents[".json"])
    with zipfile.ZipFile(io.BytesIO(source)) as z:

        def read(name):
            return z.read(RELEASE + "/" + name)

        inputs = {name: read(origin) for name, origin in FILES.items()}
        scorecard.verify(
            read("README.md").decode("utf-8"),
            inputs["Verification.json"],
            contract.public_run(full, "full"),
        )
        tracked = read(scorecard.CASES.as_posix())
        check_executions.verify(tracked, inputs["Verification.json"])
        require(
            contract.decode_json(tracked)["runs"]["full"]
            == contract.decode_json(documents[".cases"])["runs"]["full"],
            "Tracked executions do not match the archive rehearsal",
        )
        inputs["Introduction.txt"] = kit_review.introduction(
            read(kit_review.INTRO).decode("utf-8")
        )
        inputs["Transcript.txt"] = transcript(read(kit_review.SCRIPT).decode())
    inputs.update(
        {
            archive.name: source,
            archive.name + ".sha256": f"{source_hash}  {archive.name}\n".encode(),
            "START-HERE.txt": START.encode(),
            "Verification.md": documents[".md"],
            "Archive-results.json": documents[".json"],
            "Cases.json": documents[".cases"],
        }
    )
    return inputs


def package(inputs):
    files = dict(inputs)
    require("SHA256SUMS" not in files, "Reserved manifest path")
    files["SHA256SUMS"] = "".join(
        f"{checksum(body)}  {name}\n" for name, body in sorted(inputs.items())
    ).encode()
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        for name, body in sorted(files.items()):
            require(
                name not in {"", ".", ".."}
                and name.isascii()
                and name.isprintable()
                and "/" not in name
                and "\\" not in name,
                "Unsafe asset name",
            )
            info = zipfile.ZipInfo(RELEASE + "/" + name)
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            z.writestr(info, body, compress_type=zipfile.ZIP_DEFLATED)
    return out.getvalue()


def run(check):
    snapshot = review.identity()
    verified = review.check_receipt(snapshot)
    public = review.reports(verified)
    require(
        all(path.read_bytes() == body for path, body in public.items()),
        "Public report mismatch",
    )
    docs = {
        ".cases" if path.name.endswith("-cases.json") else path.suffix: body
        for path, body in public.items()
    }
    assets = collect(review.ARCHIVE, verified["full"], docs)
    from .regression129 import package as investigation

    assets["LOAN-14-investigation.zip"] = investigation()
    require(
        checksum(assets[review.ARCHIVE.name]) == snapshot["sha256"], "Archive changed"
    )
    body = package(assets)
    digest = checksum(body)
    sibling = BUNDLE.with_suffix(".zip.sha256")
    summary = f"{digest}  {BUNDLE.name}\n".encode()
    if check:
        require(BUNDLE.read_bytes() == body, "Launch bundle changed before extraction")
    totals = kit_review.verify(body, browsers=check)
    print(
        f"Verified extracted kit · {totals['archives']} archives · {totals['files']} entries"
    )
    if not check:
        with tempfile.TemporaryDirectory(dir=review.OUTPUT) as tmp:
            for f, data in [(BUNDLE, body), (sibling, summary)]:
                temp = Path(tmp) / f.name
                temp.write_bytes(data)
                temp.replace(f)
    require(
        BUNDLE.read_bytes() == body and sibling.read_bytes() == summary,
        "Launch bundle or sidecar mismatch",
    )
    print(f"{BUNDLE.name} · {len(assets) + 1} files · {digest}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument(
        "--scorecard",
        type=Path,
        help="Refresh stable totals from a complete retained full run before packaging",
    )
    mode.add_argument(
        "--build",
        action="store_true",
        help="Create and verify local assets from a successfully rehearsed archive",
    )
    mode.add_argument(
        "--check",
        action="store_true",
        help="Recreate expected bytes, verify extraction and open the tour in three browsers",
    )
    opts = parser.parse_args()
    if opts.scorecard:
        refresh(opts.scorecard)
    else:
        run(opts.check)


if __name__ == "__main__":
    main()

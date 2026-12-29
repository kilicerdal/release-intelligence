"""Rehearse the proposed Git tree from its exact local ZIP and audit a run receipt."""

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from . import ci_diagnostics, release_stages
from . import package_release as package
from . import verification_contract as contract

COMMON = contract.COMMON
FULL = contract.FULL
audit = contract.audit
inspect_results = contract.inspect_results

RELEASE = package.RELEASE
OUTPUT = package.ROOT / ".local/releases"
ARCHIVE = OUTPUT / (RELEASE + ".zip")
RECEIPT = OUTPUT / (RELEASE + "-verification.json")


def identity():
    # Inspect the whole proposed tree in a private Git index before trusting the ZIP.
    files, modes = package.candidate(preview=True)
    package.documentation.release_instructions(files, RELEASE)
    historical = [
        package.historical_checks(files),
        package.archived_evidence(files),
        package.previous_candidate(files),
        package.current_evidence(files),
        package.verify_v8(files),
    ]
    films = package.inventory(files[package.INVENTORY])
    if films.keys() & files.keys():
        raise ValueError("Detached films found in candidate")
    return {
        "archive": ARCHIVE.name,
        "sha256": package.verify_package(files, modes, ARCHIVE),
        "files": len(files),
        "relative_links": package.check_links(files),
        "historical_references": historical,
        "notices": package.licenses(files),
        "detached_inventory": len(films),
        "tour_sha256": package.checksum(files["demo/interactive/index.html"]),
        "launch_contract": release_stages.SCHEMA,
    }


def retain_failure(work, mode, archive_sha256, previous, error):
    """Keep a private, bounded explanation before the disposable ZIP is removed."""
    folder = ci_diagnostics.fresh_run(work, previous)
    details = ci_diagnostics.verification_failure(folder, mode)
    if (
        mode == "full"
        and folder is None
        and isinstance(error, subprocess.CalledProcessError)
    ):
        details = ci_diagnostics.stage_failure(
            work, "launch", {"RI_ARCHIVE_SHA256": archive_sha256}
        )
    report = {
        "archive_sha256": archive_sha256,
        "mode": mode,
        "passed": False,
        "diagnostics": details,
    }
    if isinstance(error, subprocess.CalledProcessError):
        report["process_exit"] = error.returncode
    directory = package.ROOT / ".local/review-failures"
    if directory.parent.is_symlink() or directory.is_symlink():
        raise ValueError("Invalid failure directory")
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        dir=directory, prefix=mode + "-", suffix=".json", delete=False
    ) as stream:
        stream.write(contract.encoded(report))
    return Path(stream.name)


def run(work, mode, archive_sha256):
    before = set((work / ".local/verification").glob("*"))
    launch = release_stages.path(work, "launch")
    if mode == "full" and (launch.exists() or launch.is_symlink()):
        raise ValueError("Expected a fresh launch workspace")
    try:
        subprocess.run(
            ["sh", "verify.sh", mode],
            check=True,
            cwd=work,
            env=os.environ | {"RI_ARCHIVE_SHA256": archive_sha256},
        )
        folder = ci_diagnostics.fresh_run(work, before)
        if not folder:
            raise ValueError("Expected exactly one fresh run")
        # Only successful runs can contribute to the release receipt.
        saved = retained_folder(folder.name)
        shutil.copytree(folder, saved)
        if mode == "full":
            (saved / "launch-stages.json").write_bytes(
                checked_launch(launch, archive_sha256)
            )
        return saved.name, inspect_results(saved, mode)
    except (subprocess.CalledProcessError, OSError, ValueError) as error:
        try:
            path = retain_failure(work, mode, archive_sha256, before, error)
            print(f"Private ZIP failure report · {path}", file=sys.stderr)
        except (ValueError, OSError):
            print("Could not save the ZIP failure report.", file=sys.stderr)
        raise


def checked_launch(path, archive_sha256):
    raw = ci_diagnostics.bounded_bytes(path)
    receipt = release_stages.validate(
        contract.decode_json(raw), "launch", {"archive_sha256": archive_sha256}
    )
    if not receipt["passed"]:
        raise ValueError("Launch checks failed")
    return contract.encoded(receipt)


def rehearse(snapshot):
    with tempfile.TemporaryDirectory(prefix="review-", dir="/tmp") as temp:
        checked = Path(temp) / ARCHIVE.name
        shutil.copyfile(ARCHIVE, checked)
        if package.checksum(checked.read_bytes()) != snapshot["sha256"]:
            raise ValueError("Release changed before rehearsal")
        with zipfile.ZipFile(checked) as source:
            for item in source.infolist():
                path = Path(source.extract(item, temp))
                path.chmod((item.external_attr >> 16) & 0o777)
        work = Path(temp) / RELEASE
        (work / ".local").mkdir()
        for entry in (".venv", "node_modules", ".local/tools", ".local/bridge"):
            original = package.ROOT / entry
            if original.exists():
                (work / entry).symlink_to(original, target_is_directory=True)
        data = {
            "candidate": snapshot,
            "scope": "Local ZIP with installed tools. No hosted run or human sign-off.",
            "retained": {},
        }
        for mode in ("full", "quick"):
            data["retained"][mode], data[mode] = run(work, mode, snapshot["sha256"])
        data["launch_sha256"] = package.checksum(
            checked_launch(
                retained_folder(data["retained"]["full"]) / "launch-stages.json",
                snapshot["sha256"],
            )
        )
        if identity() != snapshot:
            raise ValueError("Working tree changed during verification")
        write_reports(data, include_receipt=True)


def reports(data):
    documents = contract.public_documents(
        data["candidate"]["sha256"], {mode: data[mode] for mode in ("full", "quick")}
    )
    public = {
        OUTPUT / (RELEASE + "-public" + suffix): body
        for suffix, body in documents.items()
    }
    folders = {
        mode: retained_folder(data["retained"][mode]) for mode in ("full", "quick")
    }
    public[OUTPUT / (RELEASE + "-cases.json")] = contract.execution_document(
        folders, documents[".json"]
    )
    return public


def retained_folder(identifier):
    if not re.fullmatch("[0-9]{8}T[0-9]{12}Z", identifier):
        raise ValueError("Unexpected retained run identifier")
    return package.ROOT / ".local/verification" / identifier


def write_reports(data, *, include_receipt=False):
    outputs = reports(data)
    if include_receipt:
        outputs[RECEIPT] = contract.encoded(data)
    with tempfile.TemporaryDirectory(dir=OUTPUT) as staging:
        for dest, body in outputs.items():
            pending = Path(staging) / dest.name
            pending.write_bytes(body)
            pending.replace(dest)


def check_receipt(snapshot):
    data = contract.read_json(RECEIPT)
    if data["candidate"] != snapshot:
        raise ValueError("Receipt belongs to a different candidate")
    if "launch_contract" in snapshot:
        launch = retained_folder(data["retained"]["full"]) / "launch-stages.json"
        if package.checksum(checked_launch(launch, snapshot["sha256"])) != data.get(
            "launch_sha256"
        ):
            raise ValueError("Retained launch stages differ from the ZIP receipt")
    for mode in ("full", "quick"):
        folder = retained_folder(data["retained"][mode])
        if contract.encoded(inspect_results(folder, mode)) != contract.encoded(
            data[mode]
        ):
            raise ValueError("Retained results do not match the receipt")
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_mutually_exclusive_group(required=True)
    actions.add_argument(
        "--run",
        action="store_true",
        help="Run full and quick from a fresh candidate extraction",
    )
    actions.add_argument(
        "--check",
        action="store_true",
        help="Check the local receipt against the candidate without rerunning the tests",
    )
    actions.add_argument(
        "--public",
        action="store_true",
        help="Regenerate public summaries from a verified receipt and retained reports",
    )
    args = parser.parse_args()
    snapshot = identity()
    if args.run:
        rehearse(snapshot)
    data = check_receipt(snapshot)
    if args.public:
        write_reports(data)
    for path, body in reports(data).items():
        if contract.regular(path) != body:
            raise ValueError("Public summary differs from checked results")
    for mode in ("full", "quick"):
        print(f"{mode} · {data[mode]['executions']} test executions")
    print(f"{RELEASE} · {snapshot['sha256']}")
    print(f"Public summaries · {RELEASE}-public.md and .json · {RELEASE}-cases.json")


if __name__ == "__main__":
    main()

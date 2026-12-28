"""Rehearse the proposed Git tree from its exact local ZIP and audit a run receipt."""

import argparse
import re
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path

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
    }


def run(work, mode):
    before = set((work / ".local/verification").glob("*"))
    subprocess.run(["sh", "verify.sh", mode], check=True, cwd=work)
    created = set((work / ".local/verification").glob("*")) - before
    if len(created) != 1:
        raise ValueError("Expected exactly one fresh run")
    folder = created.pop()
    # Keep private logs available for local review. Only counts and digests enter the receipt.
    saved = package.ROOT / ".local/verification" / folder.name
    shutil.copytree(folder, saved)
    return saved.name, inspect_results(saved, mode)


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
            data["retained"][mode], data[mode] = run(work, mode)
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

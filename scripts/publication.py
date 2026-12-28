"""Offline checks of the files actually proposed for distribution."""

import hashlib
import json
import re
from html.parser import HTMLParser
from pathlib import Path

if __package__:
    from .media import detached
else:
    from media import detached

PRIVATE_NAMES = {
    ".netrc",
    ".pypirc",
    ".npmrc",
    ".git-credentials",
    ".kube",
    ".ssh",
    "credentials.json",
    "credentials.csv",
    "service-account.json",
    "auth.json",
    "storage-state.json",
    "storagestate.json",
    "cookies.json",
    "cookies.txt",
    "id_ecdsa",
    "id_dsa",
    "id_ed25519",
    "id_rsa",
    ".envrc",
    ".aws",
}
PRIVATE_SUFFIXES = {
    ".har",
    ".jsonl",
    ".ndjson",
    ".sqlite3",
    ".bak",
    ".mov",
    ".tar",
    ".gz",
    ".tgz",
    ".7z",
    ".rar",
    ".kdbx",
    ".ovpn",
    ".dmp",
    ".keystore",
    ".swp",
    ".trace",
    ".pcap",
    ".pcapng",
}
# Only reserved example addresses appear in the synthetic privacy tests.
EMAIL = re.compile(rb"[\w.+-]{1,64}@([\w.-]+\.[A-Za-z]{2,})\b")
RESERVED = {b"example.invalid", b"example.test", b"example.org", b"example.com"}
CREDENTIAL = re.compile(
    rb"(?i)\b(?:https?|postgres(?:ql)?|redis)://[^\s/@:'\"]+:[^\s/@'\"]+@"
    rb"|\b(?:AKIA|ASIA)[A-Z0-9]{16}\b|\bxox[baprs]-[A-Za-z0-9-]{20,}"
    rb"|\b(?:sk-(?:ant-|proj-)?|npm_)[a-z0-9_-]{24,}"
    rb"|\bBearer +[a-z0-9._~-]{24,}|[a-z]:\\+Users\\+[^\\]+\\+"
)


def check_public_input(name, content):
    parts = {part.casefold() for part in Path(name).parts}
    if (
        parts & PRIVATE_NAMES
        or Path(name).suffix.casefold() in PRIVATE_SUFFIXES
        or any(x.startswith((".env", ".cred")) for x in parts)
    ):
        raise ValueError("Private configuration or diagnostic output")
    if Path(name).suffix.casefold() in {".png", ".mp4"}:
        return
    if name == "compose.yaml":
        content = content.replace(
            b"postgresql:" + b"//reviewer:${RI_DB_PASSWORD}@", b""
        )
    if CREDENTIAL.search(content):
        raise ValueError(f"Potential credential or local account path in {name}")
    if any(domain.lower() not in RESERVED for domain in EMAIL.findall(content)):
        raise ValueError(f"Review contact information in {name}")


class Notices(HTMLParser):
    def __init__(self):
        super().__init__()
        self.active = False
        self.text = ""

    def handle_starttag(self, tag, attrs):
        if tag == "template" and dict(attrs).get("id") == "third-party-licenses":
            self.active = True

    def handle_endtag(self, tag):
        if tag == "template":
            self.active = False

    def handle_data(self, data):
        if self.active:
            self.text += data


def licenses(entries):
    mit = entries["LICENSE"]
    if not mit.startswith(b"MIT License") or b"Erdal Kilic" not in mit:
        raise ValueError("Missing project license or attribution")
    if (
        b"Permission is hereby granted"
        not in entries["evaluation/independent/UPSTREAM-LICENSE"]
    ):
        raise ValueError("Missing attribution for the public contract examples")
    builder = entries["scripts/studio.cjs"].decode()
    names = re.findall(r'"([^"]+/(?:LICENSE|CopyrightNotice)(?:\.md|\.txt)?)"', builder)
    notices = Notices()
    notices.feed(entries["demo/interactive/index.html"].decode())
    notices.close()
    if (
        len(set(names)) < 11
        or any(name + "\n" not in notices.text for name in names)
        or notices.active
    ):
        raise ValueError("Incomplete third-party notices in the portable tour")
    return len(names)


def archived_evidence(entries):
    counts = 0
    for file in ("verification.json", "verification-rc2.json"):
        report = json.loads(entries[f"evaluation/v5.0/{file}"])
        expected = report["additional_evidence"]["sha256"]
        if not expected:
            raise ValueError("Empty v5.0 fingerprints")
        for name, value in expected.items():
            if detached(entries, name, value):
                continue
            if name == "demo/interactive/index.html":
                name = "evaluation/history/v5.1/" + name
            if (
                name not in entries
                or hashlib.sha256(entries[name]).hexdigest() != value
            ):
                raise ValueError(f"Changed v5.0 evidence in {file}: {name}")
        counts += len(expected)
    return counts


def previous_candidate(entries):
    """Keep the v5.1 measurements verifiable as the current verifier evolves."""
    record = json.loads(entries["evaluation/v5.1/verification.json"])
    expected = record["additional_evidence"]["sha256"]
    if not expected:
        raise ValueError("Empty v5.1 fingerprints")
    for name, digest in expected.items():
        archived = "evaluation/history/v5.1/" + name
        if name in {
            "scripts/verify.py",
            "scripts/ci_evidence.py",
            "scripts/package_release.py",
            "scripts/publication.py",
        }:
            source = archived + ".txt"
        elif name == ".github/workflows/evidence.yml":
            source = "evaluation/history/v5.1/evidence.yml.txt"
        elif name == "demo/interactive/index.html":
            source = archived
        else:
            source = name
        if (
            source not in entries
            or hashlib.sha256(entries[source]).hexdigest() != digest
        ):
            raise ValueError(f"Changed v5.1 evidence: {name}")
    return len(expected)


def current_evidence(entries):
    """Refuse to distribute a verification record detached from its measured files."""
    record = json.loads(entries["evaluation/v7.0/verification.json"])
    digests = record["additional_evidence"]["sha256"]
    if not digests or record["passed"] is not True:
        raise ValueError("Incomplete v7.0 verification record")
    for name, expected in digests.items():
        if name == "demo/interactive/index.html":
            name = "evaluation/history/v7.0/" + name
        if name not in entries or hashlib.sha256(entries[name]).hexdigest() != expected:
            raise ValueError(f"Changed v7.0 input: {name}")
    return len(digests)


def verify_v8(entries):
    """Bind the public study, release tools and media to the local verification."""
    record = json.loads(entries["evaluation/v8.0/verification.json"])
    digests = record["additional_evidence"]["sha256"]
    required = {
        "app/incident/Incident.tsx",
        "demo/interactive/index.html",
        "assurance/rollout/selection.py",
        "assurance/interop/observation.json",
        "assurance/advice/data/seal.json",
        "tests/test_refund_1.py",
        "showcase/Release-Intelligence-v8.mp4",
    }
    if not required.issubset(digests) or record["passed"] is not True:
        raise ValueError("Incomplete v8.0 verification")
    checks = record["checks"]
    totals = {
        key: sum(
            checks[stage]["counts"][key] for stage in ("pytest", "java", "playwright")
        )
        for key in ("tests", "errors", "skipped", "failures")
    }
    if (
        totals != record["totals"]
        or not totals["tests"]
        or any(totals[key] for key in ("errors", "skipped", "failures"))
        or any(stage["exit"] for stage in checks.values())
    ):
        raise ValueError("Inconsistent v8.0 totals")
    for name, expected in digests.items():
        original = "evaluation/history/v8.0/" + name + ".txt"
        content = entries.get(original, entries.get(name))
        if content is None or hashlib.sha256(content).hexdigest() != expected:
            raise ValueError(f"Changed v8.0 input: {name}")
    return len(digests)

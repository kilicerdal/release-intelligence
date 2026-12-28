"""Bounded pre-publication checks on the actual ZIP bytes, including inner ZIPs."""

import io
import re
import stat
import unicodedata
import zipfile
import zlib
from pathlib import Path, PurePosixPath

if __package__:
    from .attachment_integrity import TRACE_NOTICE, screenshot
    from .publication import check_public_input
else:
    from attachment_integrity import TRACE_NOTICE, screenshot
    from publication import check_public_input

MAX_ARCHIVE = 64 * 1024**2
MAX_TOTAL = 160 * 1024**2
MAX_FILES = 4096
MAX_ARCHIVES = 32
MAX_DEPTH = 4
# These two fixed notices satisfy the historical synthetic importer contract.
# They never carry log output or a browser recording.
LOG_NOTICE = b"Synthetic demo. Raw test output omitted. See the validated XML.\n"
EXCLUDED = {
    ".git",
    ".local",
    ".venv",
    ".npmrc",
    ".pypirc",
    "node_modules",
    "__pycache__",
    "test-results",
    "playwright-report",
    "id_rsa",
    "id_ed25519",
    "trace.zip",
}
SUFFIXES = {
    ".log",
    ".key",
    ".pem",
    ".p12",
    ".pfx",
    ".crt",
    ".jks",
    ".db",
    ".sqlite",
    ".dump",
    ".stacks",
    ".zipx",
    ".bz2",
    ".xz",
    ".jar",
    ".war",
    ".webm",
}
PRIVATE = re.compile(
    rb"(?i)(?:/(?:users|(?-i:home)|private/tmp|private/var/folders|var/folders|tmp)/[a-z0-9._-]+/|[a-z]:[\\/]+users[\\/]+|/github/"
    rb"workspace/)"
    rb"|-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----"
    rb"|\b(?:gh[pousr]_|github_pat_|sk-proj-)[a-z0-9_-]{16,}"
)
MACHINE = re.compile(
    rb"""(?i)\b(?:hostname|computername|machine_name|machine|user\.home|cwd)["']?\s*[:=]\s*["'][a-z0-9_./\\-]+"""
    rb"|\bTraceback \(most recent call last\)|\btest session starts\b|\brootdir:\s+/|\bPicked up JAVA_TOOL_OPTIONS\b"
)
SECRETS = re.compile(
    rb"""(?i)\b(?:password|passwd|api[_-]?key|access[_-]?token|client[_-]?secret|private[_-]?key|authorization|auth[_-]?token)["']?\s*[:=]\s*["'][a-z0-9_./+!=~-]{6,}"""
    rb"""|\b(?:PASSWORD|API_KEY|ACCESS_TOKEN|CLIENT_SECRET|AUTH_TOKEN)=[a-zA-Z0-9_./+!-]{8,}"""
)
ESCAPED = re.compile(rb"\\u00([a-fA-F0-9]{2})")
NETWORK_ROW = re.compile(
    rb'\{"snapshot": \{"request": \{"method": "(?:GET|POST)", "url": "/api/bank/accounts'
    rb'(?:/\d+(?:/payments(?:/\d+/settle)?)?)?(?:\?timeout=true)?"\}, '
    rb'"response": \{"headers": \[\{"name": "x-ri-lines", "value": "[\d,]*"\}\], '
    rb'"status": [1-5]\d\d\}\}\}'
)


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def safe_name(name):
    path = PurePosixPath(name)
    require(
        name
        and name.isprintable()
        and "\\" not in name
        and ":" not in name
        and path.parts
        and not path.is_absolute()
        and ".." not in path.parts
        and str(path) == name
        and all(
            part.casefold() not in EXCLUDED
            and part == part.strip()
            and not part.endswith(".")
            for part in path.parts
        ),
        "Unsafe archive path",
    )
    try:
        # The name itself can reveal information, even on a nested ZIP file.
        check_public_input("member.txt", name.encode())
        if name != "test.trace":
            check_public_input(name, b"")
    except ValueError:
        raise ValueError("Private archive name") from None
    require(not PRIVATE.search(name.encode()), "Private archive name")
    return path


def check_payload(path, body):
    """Reject private artifacts even if they occur inside a renamed inner archive."""
    name = path.name
    if str(path) in ("api.log", "browser.log") and body == LOG_NOTICE:
        return
    if str(path) == "test.trace" and body == TRACE_NOTICE:
        return
    suffix = path.suffix.casefold()
    require(
        suffix not in SUFFIXES and suffix != ".trace",
        "Unexpected diagnostic or private file",
    )
    if suffix == ".network":
        require(
            str(path) == "routes.network"
            and 0 < len(body) <= 128_000
            and all(NETWORK_ROW.fullmatch(line) for line in body.splitlines()),
            "Unexpected browser capture",
        )
    # A checked-in compose recipe references a variable, never its value.
    if name == "compose.yaml":
        body = body.replace(b"postgresql:" + b"//reviewer:${RI_DB_PASSWORD}@", b"")
    if suffix in (".mp4", ".png", ".pdf"):
        require(
            {
                ".mp4": body[4:8] == b"ftyp",
                ".png": body.startswith(b"\x89PNG\r\n\x1a\n"),
                ".pdf": body.startswith(b"%PDF-"),
            }[suffix],
            "Unexpected media format",
        )
        if suffix == ".png":
            screenshot(body)
        # Inspect printable strings, including metadata.
        body = b"\n".join(re.findall(rb"[ -~]{12,}", body))
    else:
        require(b"\0" not in body, "Unexpected binary payload")
        body.decode("utf-8")
        if b"\\u00" in body:
            body = ESCAPED.sub(lambda m: bytes([int(m[1], 16)]), body)
        body = body.replace(b"\\/", b"/").replace(b'\\"', b'"')
    # Unit tests exercise the anonymizer with a reserved, fictional hostname.
    if name in {"test_executions13.py", "test_ci_diagnostics.py"}:
        body = body.replace(b"hostname=" + b'"private-host"', b"")
    try:
        check_public_input("payload.txt", body)
    except ValueError:
        raise ValueError(
            "Private configuration, credential or contact marker"
        ) from None
    require(not PRIVATE.search(body), "Local account or credential marker")
    require(not MACHINE.search(body), "Machine or log marker")
    require(not SECRETS.search(body), "Credential field")
    if suffix in {".json", ".txt", ".xml", ".network", ".html"}:
        require(
            not re.search(rb"<system-(?:out|err)(?:\s|>)", body, flags=re.IGNORECASE),
            "Raw test output",
        )
        require(
            not re.search(
                rb"\b(?:hostname|computername|machine_name)\s*[:=]\s*\w+",
                body,
                flags=re.IGNORECASE,
            ),
            "Machine field",
        )


def inspect_zip(raw, depth, totals):
    require(depth <= MAX_DEPTH, "Too many ZIP levels")
    totals["depth"] = max(depth, totals["depth"])
    totals["archives"] += 1
    require(totals["archives"] <= MAX_ARCHIVES, "Too many archives")
    require(
        len(raw) <= MAX_ARCHIVE
        and raw.startswith(b"PK\x03\x04")
        and raw[-22:-18] == b"PK\x05\x06"
        and raw[-2:] == b"\0\0",
        "Unexpected ZIP envelope",
    )
    # Reject excessive central directories before constructing all ZipInfo objects.
    remaining = MAX_FILES - totals["files"]
    require(
        int.from_bytes(raw[-12:-10], "little") <= remaining
        and int.from_bytes(raw[-10:-6], "little") <= MAX_FILES * 1024,
        "Too many archive records",
    )
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        require(not z.comment and z.infolist(), "Expected a plain nonempty archive")
        seen = set()
        for info in z.infolist():
            path = safe_name(info.filename)
            identity = unicodedata.normalize("NFC", info.filename).casefold()
            require(
                identity not in seen
                and info.orig_filename == info.filename
                and not info.comment
                and not info.extra
                and not info.is_dir()
                and stat.S_IFMT(info.external_attr >> 16) in (0, stat.S_IFREG)
                and not (info.flag_bits & 1)
                and info.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED),
                "Unexpected ZIP member or metadata",
            )
            seen.add(identity)
            totals["files"] += 1
            totals["bytes"] += info.file_size
            require(
                totals["files"] <= MAX_FILES
                and totals["bytes"] <= MAX_TOTAL
                and info.file_size <= MAX_ARCHIVE,
                "Archive expansion limit",
            )
            payload = z.read(info)
            require(len(payload) == info.file_size, "Incomplete ZIP member")
            if path.suffix.casefold() == ".zip" or payload.startswith(b"PK\x03\x04"):
                require(
                    path.suffix.casefold() not in SUFFIXES | {".trace", ".network"},
                    "Unexpected nested archive name",
                )
                inspect_zip(payload, depth + 1, totals)
            else:
                check_payload(path, payload)


def scan_archive(source):
    """Scan a bounded local ZIP or ZIP bytes without extracting any files."""
    if isinstance(source, bytes):
        raw = source
    else:
        path = Path(source)
        require(path.is_file() and not path.is_symlink(), "Expected a regular archive")
        with path.open("rb") as stream:
            raw = stream.read(MAX_ARCHIVE + 1)
    totals = {"archives": 0, "files": 0, "bytes": 0, "depth": 0}
    try:
        inspect_zip(raw, 1, totals)
    except (zipfile.BadZipFile, RuntimeError, UnicodeError, EOFError, zlib.error):
        raise ValueError("Unreadable archive or invalid text encoding") from None
    return totals

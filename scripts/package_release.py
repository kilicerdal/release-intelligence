"""Check proposed release inputs and create a repeatable local source archive."""

import argparse
import hashlib
import io
import json
import os
import re
import stat
import subprocess
import tempfile
import zipfile
from pathlib import Path

if __package__:
    from . import documentation
    from .archive_privacy import scan_archive
    from .media import INVENTORY, detached, inventory
    from .publication import (
        archived_evidence,
        check_public_input,
        current_evidence,
        licenses,
        previous_candidate,
        verify_v8,
    )
else:
    import documentation
    from archive_privacy import scan_archive
    from media import INVENTORY, detached, inventory
    from publication import (
        archived_evidence,
        check_public_input,
        current_evidence,
        licenses,
        previous_candidate,
        verify_v8,
    )

ROOT = Path(__file__).resolve().parents[1]
TAG = json.loads((ROOT / "app/release.json").read_bytes())["tag"]
if not re.fullmatch(r"v\d+\.\d+\.\d+(?:-rc\.\d+)?", TAG):
    raise ValueError("Invalid release tag")
RELEASE = "Release-Intelligence-" + TAG
BLOCKED = {
    ".local",
    ".git",
    "node_modules",
    ".venv",
    ".next",
    "__pycache__",
    ".pytest_cache",
    ".ruff_cache",
    "test-results",
    "playwright-report",
    "target",
    ".hypothesis",
    ".DS_Store",
    "next-env.d.ts",
    ".npmrc",
    ".netrc",
    ".aws",
    "id_rsa",
    "id_ed25519",
}
PRIVATE = {
    ".crt",
    ".key",
    ".pem",
    ".cer",
    ".pfx",
    ".p12",
    ".jks",
    ".webm",
    ".log",
    ".dump",
    ".class",
    ".tsbuildinfo",
    ".pyc",
    ".zip",
    ".db",
    ".sqlite",
}
SECRETS = re.compile(
    rb"-----BEGIN (?:[A-Z]+ )*PRIVATE KEY-----|(?:gh[pousr]_|github_pat_|sk-proj-)[A-Za-z0-9_-]{16,}|/(?:Users|home)/[\w.-]+/|/private/tmp/ri[\w-]+/"
)


def checksum(content):
    return hashlib.sha256(content).hexdigest()


def validate(name, content):
    path = Path(name)
    check_public_input(name, content)
    if (
        path.is_absolute()
        or name == "SHA256SUMS"
        or "\\" in name
        or ".." in path.parts
        or path.suffix.lower() in PRIVATE
        or {part.casefold() for part in path.parts}
        & {item.casefold() for item in BLOCKED}
        or any(s.startswith((".env", ".cred")) for s in path.parts)
        or any(ord(c) < 32 for c in name)
    ):
        raise ValueError(f"Private or generated path: {name}")
    if path.suffix not in {".png", ".mp4"} and SECRETS.search(content):
        raise ValueError(f"Check for credentials or a local path in {name}")


def git(*args, env=None, data=None):
    return subprocess.check_output(
        ["git", "--no-optional-locks", *args], cwd=ROOT, env=env, input=data
    )


def read_tree():
    raw = git("ls-files", "--cached", "--others", "--exclude-standard", "-z")
    entries = {}
    for name in sorted(set(raw.decode().split("\x00")) - {""}):
        path = ROOT / name
        if not path.is_file() or path.is_symlink() or path.resolve() != path:
            raise ValueError(f"Expected a regular file: {name}")
        entries[name] = path.read_bytes()
        validate(name, entries[name])
    return entries


def read_index(env=None):
    """Read the actual stage-zero blobs, including the executable bit."""
    paths = {}
    for record in git("ls-files", "--stage", "-z", env=env).split(b"\0"):
        if not record:
            continue
        header, path = record.split(b"\t", 1)
        mode, oid, stage = header.split()
        name = path.decode()
        if stage != b"0" or mode not in {b"100644", b"100755"}:
            raise ValueError(f"Unmerged or non-regular index entry: {name}")
        paths[name] = int(mode, 8), oid
    if not paths:
        raise ValueError("No staged files. Use --preview-index for a first push.")
    objects = io.BytesIO(
        git(
            "cat-file",
            "--batch",
            env=env,
            data=b"".join(oid + b"\n" for _, oid in paths.values()),
        )
    )
    entries, modes = {}, {}
    for name, (mode, oid) in paths.items():
        header = objects.readline().split()
        if len(header) != 3 or header[:2] != [oid, b"blob"]:
            raise ValueError(f"Missing index blob: {name}")
        entries[name] = objects.read(int(header[2]))
        if objects.read(1) != b"\n":
            raise ValueError(f"Incomplete index blob: {name}")
        validate(name, entries[name])
        modes[name] = mode
    return entries, modes


def checked_index(files, modes, env=None):
    staged, staged_modes = read_index(env)
    for name in sorted(files.keys() | staged.keys()):
        if name not in staged:
            raise ValueError(f"Missing from index: {name}")
        if name not in files:
            raise ValueError(f"Unexpected index entry: {name}")
        if staged[name] != files[name] or staged_modes[name] != modes[name]:
            raise ValueError(f"Index content or mode differs: {name}")
    # Empty intent-to-add entries can otherwise look like staged empty files.
    if git("diff", "--no-ext-diff", "--no-textconv", "--name-only", "-z", env=env):
        raise ValueError("Unstaged changes or intent-to-add entries remain")
    return staged, staged_modes


def candidate(*, staged=False, preview=False):
    files = read_tree()
    modes = {
        name: 0o100755 if (ROOT / name).stat().st_mode & stat.S_IXUSR else 0o100644
        for name in files
    }
    if preview:
        # Neither the real index nor its object store receives the proposed files.
        with tempfile.TemporaryDirectory() as location:
            objects = Path(location) / "objects"
            objects.mkdir()
            env = dict(
                os.environ,
                GIT_INDEX_FILE=str(Path(location) / "index"),
                GIT_OBJECT_DIRECTORY=str(objects),
            )
            git("read-tree", "--empty", env=env)
            git("add", "--all", env=env)
            return checked_index(files, modes, env)
    if staged:
        return checked_index(files, modes)
    return files, modes


def check_links(entries):
    return documentation.validate_links(entries)[0]


def historical_checks(entries):
    files = json.loads(entries["evaluation/v4/checks.json"])["sha256"]
    for name, expected in files.items():
        if detached(entries, name, expected):
            continue
        old = f"evaluation/history/v4.0/{name}.txt"
        source = entries.get(old, entries.get(name))
        if source is None or checksum(source) != expected:
            raise ValueError(f"Historical v4.0 file changed: {name}")
    return len(files)


def package_tree(entries):
    sums = "".join(
        f"{checksum(entries[name])}  {name}\n" for name in sorted(entries)
    ).encode()
    return {**entries, "SHA256SUMS": sums}


def verify_package(entries, modes, path):
    tree = package_tree(entries)
    with zipfile.ZipFile(path) as archive:
        names = {RELEASE + "/" + name for name in tree}
        if len(archive.infolist()) != len(tree) or set(archive.namelist()) != names:
            raise ValueError("Archive paths do not match the candidate")
        for name, body in tree.items():
            info = archive.getinfo(RELEASE + "/" + name)
            if (
                info.create_system != 3
                or info.external_attr >> 16 != modes.get(name, 0o100644)
                or info.file_size != len(body)
                or archive.read(info) != body
            ):
                raise ValueError(f"Archive content or mode differs: {name}")
    digest = checksum(path.read_bytes())
    sidecar = path.with_suffix(".zip.sha256")
    if sidecar.exists() and sidecar.read_text() != f"{digest}  {path.name}\n":
        raise ValueError("Archive checksum differs from its saved checksum")
    scan_archive(path)
    return digest


def write_package(entries, destination, modes=None):
    modes = modes or {}
    tree = package_tree(entries)
    destination.mkdir(parents=True, exist_ok=True)
    output = destination / (RELEASE + ".zip")
    with tempfile.TemporaryDirectory(dir=destination) as scratch:
        temp = Path(scratch) / output.name
        with zipfile.ZipFile(temp, "w") as archive:
            for name in sorted(tree):
                info = zipfile.ZipInfo(RELEASE + "/" + name)
                info.create_system = 3
                info.external_attr = modes.get(name, 0o100644) << 16
                archive.writestr(
                    info,
                    tree[name],
                    compress_type=zipfile.ZIP_DEFLATED,
                    compresslevel=7,
                )
        digest = verify_package(entries, modes, temp)
        temp.replace(output)
    output.with_suffix(".zip.sha256").write_text(f"{digest}  {output.name}\n")
    return output, digest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument(
        "--staged",
        action="store_true",
        help="Require Git index and working files to match",
    )
    source.add_argument(
        "--preview-index",
        action="store_true",
        help="Rehearse a first push with a disposable index and object store",
    )
    action = parser.add_mutually_exclusive_group()
    action.add_argument(
        "--check", action="store_true", help="Validate without packaging"
    )
    action.add_argument(
        "--verify",
        type=Path,
        metavar="ZIP",
        help="Check an existing ZIP without replacing it",
    )
    args = parser.parse_args()
    entries, modes = candidate(staged=args.staged, preview=args.preview_index)
    links, sections = documentation.validate_links(entries)
    documentation.setup(entries["README.md"].decode(), entries)
    documentation.release_instructions(entries, RELEASE)
    print(
        f"Instructions · {sections} Markdown sections · release, Docker, native and Java commands checked"
    )
    media = inventory(entries[INVENTORY])
    if media.keys() & entries.keys():
        raise ValueError("Historical films belong in the separate media archive")
    print(
        f"{len(media)} detached films · pinned inventory only · use scripts.media to verify bytes"
    )
    origin = (
        "preview index"
        if args.preview_index
        else "Git index"
        if args.staged
        else "working tree"
    )
    print(
        f"{origin} · {len(entries)} files · {links} relative Markdown links · {historical_checks(entries)} original v4.0 checks"
    )
    print(
        f"Publication · {archived_evidence(entries)} v5.0 and {previous_candidate(entries)} v5.1 fingerprints · {current_evidence(entries)} v7.0 inputs · {verify_v8(entries)} v8.0 fingerprints · project and upstream licenses · {licenses(entries)} embedded notices"
    )
    if args.verify:
        digest = verify_package(entries, modes, args.verify)
        print(f"Verified paths, bytes, modes and manifest · SHA-256 {digest}")
    elif not args.check:
        path, digest = write_package(entries, ROOT / ".local/releases", modes)
        print(f"{path.name} · SHA-256 {digest}")


if __name__ == "__main__":
    main()

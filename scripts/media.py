"""Build or check the detached historical recordings, without extracting them."""

import argparse
import hashlib
import json
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INVENTORY = "evaluation/v8.4/media.json"
PIN = "4011acf2f91e5031d97c29e796465ff96c9706caae5d1caac1fa2768eaab130e"
ARCHIVE = "Release-Intelligence-historical-media.zip"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def inventory(content):
    if digest(content) != PIN:
        raise ValueError("Historical media inventory changed")
    return json.loads(content)


def detached(entries, name, expected):
    if not name.endswith(".mp4") or INVENTORY not in entries:
        return False
    records = inventory(entries[INVENTORY])
    if name not in records:
        return False
    if name in entries or records[name]["sha256"] != expected:
        raise ValueError(f"Historical film reference differs: {name}")
    return True


def verify(path, records):
    with zipfile.ZipFile(path) as source:
        if sorted(source.namelist()) != sorted(records):
            raise ValueError("Unexpected, duplicate or missing media")
        for name, item in records.items():
            if (
                source.getinfo(name).file_size != item["bytes"]
                or digest(source.read(name)) != item["sha256"]
            ):
                raise ValueError(f"Media changed: {name}")
    return digest(path.read_bytes())


def build(root, destination, records):
    destination.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as scratch:
        temporary = Path(scratch) / ARCHIVE
        with zipfile.ZipFile(temporary, "w") as archive:
            for name in sorted(records):
                path = root / name
                if (
                    not path.is_file()
                    or path.resolve() != path
                    or path.stat().st_size != records[name]["bytes"]
                ):
                    raise ValueError(f"Missing or invalid original recording: {name}")
                archive.writestr(
                    zipfile.ZipInfo(name),
                    path.read_bytes(),
                    compress_type=zipfile.ZIP_DEFLATED,
                    compresslevel=7,
                )
        checksum = verify(temporary, records)
        temporary.replace(destination)
    return checksum


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--build", action="store_true")
    mode.add_argument("--verify", type=Path, metavar="ZIP")
    args = parser.parse_args()
    records = inventory((ROOT / INVENTORY).read_bytes())
    path = args.verify or ROOT / ".local/releases" / ARCHIVE
    checksum = build(ROOT, path, records) if args.build else verify(path, records)
    print(f"{len(records)} verified recordings · {checksum}  {path.name}")


if __name__ == "__main__":
    main()

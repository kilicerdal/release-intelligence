"""Portable probe for bounded JSON rules or a separately trusted Python runner."""

import argparse
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path


def decode(data):
    def unique(pairs):
        out = dict(pairs)
        if len(out) != len(pairs):
            raise ValueError("Duplicate key")
        return out

    return json.loads(data, object_pairs_hook=unique)


def validate(spec):
    path = spec.get("path") if isinstance(spec, dict) else None
    if (
        not isinstance(path, str)
        or not re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9._/-]{0,179}", path)
        or any(k in {"", ".", "..", ".git"} for k in path.split("/"))
    ):
        raise ValueError("Expected one relative repository file")
    kind = spec.get("kind")
    if kind == "json" and set(spec) == {"kind", "path", "key", "expected"}:
        target = spec["expected"]
        if (
            not isinstance(spec["key"], str)
            or not spec["key"]
            or type(target) not in (str, int, bool, float)
            or type(target) is float
            and not math.isfinite(target)
        ):
            raise ValueError("Invalid JSON expectation")
    elif kind == "refund" and set(spec) == {
        "kind",
        "path",
        "principal",
        "first",
        "second",
    }:
        values = [spec[n] for n in ("principal", "first", "second")]
        if (
            any(type(n) is not int or n < 1 for n in values)
            or spec["first"] > spec["principal"]
        ):
            raise ValueError("Invalid payment control")
    elif kind == "python" and set(spec) == {"kind", "path", "signature"}:
        if not isinstance(spec["signature"], str) or not re.fullmatch(
            r"[A-Z][A-Z0-9_-]{1,49}", spec["signature"]
        ):
            raise ValueError("Expected a failure signature")
    else:
        raise ValueError("Unknown probe type or unexpected fields")
    return spec


def execute(spec, body, runner):
    # The operator chooses the trusted runner explicitly. Repository files are
    # exported one at a time as data, never installed or run automatically.
    if not runner:
        raise ValueError("Supply the trusted Python probe explicitly")
    with tempfile.TemporaryDirectory() as location:
        work = Path(location)
        source = work / spec["path"]
        source.parent.mkdir(exist_ok=True, parents=True)
        source.write_bytes(body)
        env = {
            "PATH": os.environ.get("PATH", os.defpath),
            "HOME": location,
            "TMPDIR": location,
        }
        try:
            command = [sys.executable, "-I", "-B", "-", spec["path"]]
            with tempfile.TemporaryFile() as log:
                proc = subprocess.run(
                    command,
                    check=False,
                    input=runner,
                    stdout=log,
                    stderr=subprocess.DEVNULL,
                    cwd=work,
                    env=env,
                    timeout=5,
                )
                log.seek(0)
                value = log.read(256).strip()
        except (OSError, subprocess.TimeoutExpired):
            return "UNRESOLVED"
    if proc.returncode == 0 and value == b"PASS":
        return "PASS"
    if proc.returncode == 1 and value == spec["signature"].encode():
        return "BLOCK"
    return "UNRESOLVED"


def assess(spec, body, runner=None):
    if not body or b"\0" in body:
        return "UNRESOLVED"
    if spec["kind"] == "python":
        return execute(spec, body, runner)
    try:
        values = decode(body)
        if not isinstance(values, dict):
            return "UNRESOLVED"
        if spec["kind"] == "json":
            actual = values[spec["key"]]
            expected = spec["expected"]
            if isinstance(actual, float) and not math.isfinite(actual):
                return "UNRESOLVED"
            return (
                "PASS"
                if type(actual) is type(expected) and actual == expected
                else "BLOCK"
            )
        allowance = values["graceCents"]
        if type(allowance) is not int or allowance < 0:
            return "UNRESOLVED"
        remaining = spec["principal"] - spec["first"]
        approved = spec["second"] <= remaining + allowance
        credited = spec["first"] + (spec["second"] if approved else 0)
        return "BLOCK" if credited > spec["principal"] else "PASS"
    except (ValueError, KeyError, RecursionError, UnicodeError):
        return "UNRESOLVED"


def repeat(spec, body, runner=None):
    first = assess(spec, body, runner)
    return first if first == assess(spec, body, runner) else "UNRESOLVED"


def replay():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--trust-runner",
        action="store_true",
        help="Allow execution of the bundled runner after inspecting it",
    )
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    manifest = decode((root / "digests.json").read_bytes())
    files = {}
    for name, digest in manifest.items():
        if name not in {
            "replay.py",
            "report.json",
            "probe.json",
            "passing.txt",
            "failing.txt",
            "runner.py.txt",
            "difference.patch",
            "README.txt",
        }:
            raise ValueError("Unknown file")
        path = root / name
        if not path.is_file() or path.is_symlink():
            raise ValueError("Missing bundle input")
        value = path.read_bytes()
        if hashlib.sha256(value).hexdigest() != digest:
            raise ValueError(f"Changed bundle file {name}")
        files[name] = value
    spec = validate(decode(files["probe.json"]))
    report = decode(files["report.json"])
    if spec["kind"] == "python" and not args.trust_runner:
        parser.error(
            "Review the runner first. Supply --trust-runner only for code you trust."
        )
    runner = files.get("runner.py.txt")
    statuses = [
        repeat(spec, files[name], runner) for name in ("passing.txt", "failing.txt")
    ]
    if statuses != ["PASS", "BLOCK"]:
        raise ValueError("Boundary did not reproduce")
    print(report["parent"], "PASS")
    print(report["firstBad"], "BLOCK")


if __name__ == "__main__":
    replay()

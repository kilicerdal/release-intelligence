"""Measure the same targeted pytest suite in two trusted source trees.

Reading and validating an existing receipt requires only the standard library.
Generation alone requires coverage.py 7.12.0 and the project's test environment.
"""

import argparse
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
BASE = "Release-Intelligence-v15.0.0"
ARCHIVE = "f77159ca9d455e8128e167ddd556786ec1c60dbdc0841aecf11056711e06d98a"
TOOL = "7.12.0"
TREES = ("assurance/intake", "assurance/rollout")
TESTS = ("tests/test_intake.py", "tests/test_rollout*.py")


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()


def require(ok):
    if not ok:
        raise ValueError("Invalid coverage receipt or measurement inputs")


def inventory(root):
    def hashes(paths):
        files = {}
        for path in sorted(paths):
            require(
                path.is_file()
                and not path.is_symlink()
                and path.resolve().is_relative_to(root.resolve())
            )
            files[path.relative_to(root).as_posix()] = digest(path.read_bytes())
        return files

    return (
        hashes(p for tree in TREES for p in (root / tree).rglob("*.py")),
        hashes(p for pattern in TESTS for p in root.glob(pattern)),
    )


def metric(covered, executable):
    require(
        type(covered) is int and type(executable) is int and 0 <= covered <= executable
    )
    return {
        "covered": covered,
        "executable": executable,
        "percent": round(100 * covered / executable, 2) if executable else None,
    }


def totals(files):
    return {
        name: metric(
            sum(row[name]["covered"] for row in files.values()),
            sum(row[name]["executable"] for row in files.values()),
        )
        for name in ("lines", "branches")
    }


def receipt(tag, archive, source, tests, passed, files):
    require(re.fullmatch(r"v\d+\.\d+\.\d+", tag, re.ASCII))
    require(archive is None or re.fullmatch("[0-9a-f]{64}", archive))
    if tag == "v15.0.0":
        require(archive == ARCHIVE)
    require(type(passed) is int and passed > 0)
    require(isinstance(source, dict) and isinstance(tests, dict))
    require(
        all(
            re.fullmatch(r"assurance/(intake|rollout)/(?:\w+/)*\w+\.py", name, re.ASCII)
            for name in source
        )
    )
    require(all(f"{tree}/__init__.py" in source for tree in TREES))
    require("tests/test_intake.py" in tests and "tests/test_rollout.py" in tests)
    require(
        all(
            re.fullmatch(r"tests/test_(intake|rollout\w*)\.py", name, re.ASCII)
            for name in tests
        )
    )
    require(
        all(
            re.fullmatch("[0-9a-f]{64}", value)
            for value in [*source.values(), *tests.values()]
        )
    )
    require(files.keys() == source.keys())
    checked = {
        path: {
            name: metric(row[name]["covered"], row[name]["executable"])
            for name in ("lines", "branches")
        }
        for path, row in files.items()
    }
    total = totals(checked)
    require(all(row["covered"] > 0 for row in total.values()))
    return {
        "schema": "ri-coverage-1",
        "tag": tag,
        "sourceZipSha256": archive,
        "instrument": "coverage.py",
        "version": TOOL,
        "scopeSha256": digest(canonical(source)),
        "testsSha256": digest(canonical(tests)),
        "sourceFiles": source,
        "testFiles": tests,
        "testsPassed": passed,
        "files": checked,
        "totals": total,
    }


def validate(data, root=None):
    """Recount raw numerators and denominators and optionally verify a checkout."""
    try:
        expected = receipt(
            data["tag"],
            data["sourceZipSha256"],
            data["sourceFiles"],
            data["testFiles"],
            data["testsPassed"],
            data["files"],
        )
        require(canonical(data) == canonical(expected))
        if root is not None:
            require(inventory(Path(root)) == (data["sourceFiles"], data["testFiles"]))
    except (KeyError, TypeError, AttributeError, OverflowError, OSError) as exc:
        raise ValueError("Invalid coverage receipt") from exc
    return data


def extract(path, folder):
    raw = path.read_bytes()
    manifest = (ROOT / "evaluation/publication/assets.txt").read_text().splitlines()
    require(digest(raw) == ARCHIVE and f"{ARCHIVE}  {BASE}.zip" in manifest)
    root = folder / BASE
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        for item in z.infolist():
            dest = folder / item.filename
            mode = item.external_attr >> 16
            require(
                dest.resolve().is_relative_to(root.resolve())
                and mode in (0o100644, 0o100755)
            )
            dest.parent.mkdir(parents=True, exist_ok=True)
            with dest.open("xb") as stream:
                stream.write(z.read(item))
            dest.chmod(mode & 0o777)
    (root / ".venv").symlink_to(ROOT / ".venv", target_is_directory=True)
    return root


def measure(archive, folder):
    import coverage

    require(coverage.__version__ == TOOL)
    root = extract(archive, folder) if archive else ROOT
    tag = (
        "v15.0.0"
        if archive
        else json.loads((ROOT / "app/release.json").read_bytes())["tag"]
    )
    source, tests = inventory(root)
    if archive:
        require(tests == inventory(ROOT)[1])
    xml = folder / "tests.xml"
    report = folder / "report.json"
    env = {
        "PATH": os.environ["PATH"],
        "HOME": str(folder),
        "PYTHONPATH": os.pathsep.join(
            [str(Path(coverage.__file__).resolve().parents[1]), str(root)]
        ),
        "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONHASHSEED": "0",
        "COVERAGE_FILE": str(folder / ".coverage"),
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_NOSYSTEM": "1",
    }

    def instrument(command, *args):
        subprocess.run(
            [
                sys.executable,
                "-m",
                "coverage",
                command,
                "--rcfile=" + os.devnull,
                *args,
            ],
            cwd=root,
            env=env,
            check=True,
            timeout=600,
        )

    # Only the initiating pytest process is traced. The source directories
    # include unimported modules, so zero-hit files stay in the denominator.
    instrument(
        "run",
        "--branch",
        "--source=" + ",".join(TREES),
        "-m",
        "pytest",
        "-q",
        "-p",
        "no:cacheprovider",
        "-p",
        "_hypothesis_pytestplugin",
        f"--junitxml={xml}",
        *sorted(tests),
    )
    instrument("json", "-o", str(report))
    cases = ET.parse(xml).findall(".//testcase")
    require(cases and all(not list(case) for case in cases))
    identities = {(case.get("classname"), case.get("name")) for case in cases}
    require(len(identities) == len(cases))
    require({name.replace(".", "/") + ".py" for name, _ in identities} == set(tests))
    raw = json.loads(report.read_bytes())
    require(raw["meta"]["branch_coverage"] is True and raw["meta"]["version"] == TOOL)
    files = {}
    for name, row in raw["files"].items():
        counts = row["summary"]
        files[name] = {
            "lines": metric(counts["covered_lines"], counts["num_statements"]),
            "branches": metric(counts["covered_branches"], counts["num_branches"]),
        }
    data = receipt(tag, ARCHIVE if archive else None, source, tests, len(cases), files)
    return validate(data, root)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", action="store_true", required=True)
    parser.add_argument("--archive", type=Path, help="Pinned v15.0.0 source ZIP")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        parser.error("Choose an unused output path")
    with tempfile.TemporaryDirectory(prefix="ri-coverage-") as folder:
        data = measure(args.archive, Path(folder).resolve())
    with args.out.open("x") as output:
        json.dump(data, output, sort_keys=True, indent=2)
        output.write("\n")
    print(data["tag"], data["testsPassed"], data["totals"])


if __name__ == "__main__":
    main()

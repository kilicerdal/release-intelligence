"""Temporary local wheels for testing the composite action without an index.

These five dependencies have no entry points or installed data outside
site-packages. Repack only their recorded payloads. The wheels exist only for
the duration of the test and never enter a release archive.
"""

import csv
import hashlib
import io
import os
import subprocess
import sys
from base64 import urlsafe_b64encode
from email import message_from_string
from importlib.metadata import distribution
from pathlib import Path
from zipfile import ZipFile

from packaging.tags import parse_tag, sys_tags

PACKAGES = {
    "annotated-types",
    "pydantic",
    "pydantic-core",
    "typing-extensions",
    "typing-inspection",
}


def build_wheels(folder):
    """Return the local wheel addresses expected in pip's installation report."""
    supported = list(sys_tags())
    wheels = set()
    for package in sorted(PACKAGES):
        dist = distribution(package)
        metadata = message_from_string(dist.read_text("WHEEL"))
        tags = {tag for row in metadata.get_all("Tag") for tag in parse_tag(row)}
        compatible = next(tag for tag in supported if tag in tags)
        stem = package.replace("-", "_") + "-" + dist.version
        wheel = folder / f"{stem}-{compatible}.whl"
        record = f"{stem}.dist-info/RECORD"
        table = io.StringIO()
        rows = csv.writer(table)
        root = Path(dist.locate_file("")).resolve()
        with ZipFile(wheel, "x") as output:
            for item in dist.files:
                if item.suffix == ".pyc" or item.name in {
                    "RECORD",
                    "INSTALLER",
                    "REQUESTED",
                    "direct_url.json",
                }:
                    continue
                path = item.locate()
                if (
                    item.is_absolute()
                    or ".." in item.parts
                    or not path.resolve().is_relative_to(root)
                ):
                    raise ValueError("Unexpected file outside the action dependencies")
                data = path.read_bytes()
                digest = (
                    urlsafe_b64encode(hashlib.sha256(data).digest())
                    .decode()
                    .rstrip("=")
                )
                if (
                    not item.hash
                    or item.hash.mode != "sha256"
                    or item.hash.value != digest
                ):
                    raise ValueError(f"Installed {package} differs from its RECORD")
                output.writestr(str(item), data)
                rows.writerow((str(item), "sha256=" + digest, len(data)))
            rows.writerow((record, "", ""))
            output.writestr(record, table.getvalue())
        wheels.add(wheel.as_uri())
    return wheels


def invoke(step, root, workspace, runner, context, report):
    """Run the composite Bash step with an isolated checkout and local wheels."""
    config = root / "pip.conf"
    config.write_text(
        "[install]\nno-index = true\nno-cache-dir = true\n"
        f"find-links = {(root / 'wheels').as_uri()}\nreport = {report}\n"
    )
    return subprocess.run(
        ["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", step["run"]],
        cwd=workspace,
        check=False,
        env={
            **context,
            "PATH": str(Path(sys.executable).parent) + os.pathsep + os.environ["PATH"],
            "GITHUB_ACTION_PATH": str(Path(__file__).resolve().parents[1]),
            "RUNNER_TEMP": str(runner),
            "HOME": str(root),
            "PIP_CONFIG_FILE": str(config),
        },
        text=True,
        capture_output=True,
        timeout=60,
    )

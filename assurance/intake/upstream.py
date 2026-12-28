"""Collect reviewed upstream test files from the installed distribution."""

import os
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

from .junit import MAX_XML, validated_root


@contextmanager
def replay(dist, package, *modules):
    # The verification tree symlinks its virtual environment. Resolve the same
    # physical root for collection, imports and JUnit IDs on every runner.
    site = dist.locate_file("").resolve(strict=True)
    paths = [f"{package}/tests/{module}.py" for module in modules]
    with TemporaryDirectory() as directory:
        report = Path(directory) / "suite.xml"
        subprocess.run(
            [
                sys.executable,
                "-I",
                "-m",
                "pytest",
                "-q",
                "-p",
                "no:cacheprovider",
                "-c",
                os.devnull,
                "--rootdir",
                str(site),
                f"--junitxml={report}",
                *paths,
            ],
            cwd=site,
            env={
                **{k: v for k, v in os.environ.items() if not k.startswith("PYTEST_")},
                "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
            },
            check=True,
            timeout=60,
        )
        yield report


def normalized_root(report, package):
    with report.open("rb") as stream:
        root = validated_root(stream.read(MAX_XML + 1))
    for suite in root:
        for attr in ("hostname", "timestamp", "time"):
            suite.attrib.pop(attr, None)
        for case in suite:
            if not case.attrib["classname"].startswith(f"{package}.tests."):
                raise ValueError("Unexpected upstream test module")
            case.attrib.pop("time", None)
    return root

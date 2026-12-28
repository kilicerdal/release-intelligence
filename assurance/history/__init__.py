"""Historical TypeScript controls, first-bad commit search and deployment ordering."""

from pathlib import Path
from tempfile import TemporaryDirectory

from . import historical, investigation, merge
from .probe import decode


def report():
    with TemporaryDirectory() as directory:
        root = Path(directory)
        return {
            "historical": historical.run(),
            "bisect": investigation.demo(root / "chain")[0],
            "merge": merge.experiment(root / "staged"),
        }


def verify():
    data = report()
    if data != decode((historical.DATA / "report.json").read_bytes()):
        raise ValueError("Recorded history comparison changed")
    return data

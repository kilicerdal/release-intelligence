"""Replay the actual installed package tests against reviewed, frozen case IDs."""

from importlib.metadata import distribution
from pathlib import Path
from xml.etree import ElementTree as ET

from assurance.intake.evidence import Packet, assess, inventory
from assurance.intake.upstream import normalized_root, replay

ROOT = Path(__file__).resolve().parents[2]
PACKAGES = {
    "referencing": (
        "test_core",
        "python-jsonschema/referencing",
        "referencing/_core.py",
        "REF-1",
        "Reference resolution and registry behavior",
    ),
    "certifi": (
        "test_certify",
        "certifi/python-certifi",
        "certifi/core.py",
        "CRT-1",
        "Certificate bundle packaging",
    ),
}


def normalize(out, name):
    return ET.tostring(normalized_root(out, name), encoding="unicode")


def run(name, *, record=False):
    module, repo, path, key, title = PACKAGES[name]
    dist = distribution(name)
    with replay(dist, name, module) as report:
        xml = normalize(report, name)
    source = ROOT / f"evaluation/v8.0/{name}.json"
    if record:
        saved = Packet.model_validate(
            {
                "revision": dist.version,
                "changed": [path],
                "report": xml,
                "policy": {
                    "repo": repo,
                    "workflow": ".github/workflows/ci.yml",
                    "dependencies": [],
                    "requirements": [
                        {
                            "key": key,
                            "title": title,
                            "severity": "High",
                            "paths": [path],
                            "tests": sorted(inventory(xml)),
                        }
                    ],
                },
            }
        )
        source.write_text(saved.model_dump_json(indent=2) + "\n")
    saved = Packet.model_validate_json(source.read_text())
    result = assess(saved.model_copy(update={"report": xml}))
    if (
        saved.revision != dist.version
        or result["hard"]
        or result["risks"]
        or result["tests"] != inventory(saved.report)
        or set(result["tests"]) != set(result["rows"][0]["tests"])
    ):
        raise ValueError(f"{name} differs from the reviewed case inventory")
    return len(result["tests"])

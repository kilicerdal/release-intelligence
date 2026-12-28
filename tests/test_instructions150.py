"""A real link to a historical document can still give the wrong release recipe."""

from pathlib import Path

import pytest

from scripts import documentation, scorecard
from scripts.package_release import RELEASE

ROOT = Path(__file__).resolve().parents[1]
VERSION = documentation.edition(RELEASE)
GUIDE = VERSION.upper().replace(".", "") + ".md"


@pytest.fixture
def instructions():
    files = ["README.md"] + [
        "docs/" + name
        for name in (
            "README.md",
            "ENGINEERING129.md",
            "PUBLICATION.md",
            "VERIFY.md",
            "VERIFICATION11.md",
            GUIDE,
            "V134.md",
            "V144.md",
        )
    ]
    return {name: (ROOT / name).read_bytes() for name in files}


def test_active_instructions_and_historical_guides_can_coexist(instructions):
    documentation.release_instructions(instructions, RELEASE)
    assert scorecard.RELATIVE.parent == Path("evaluation") / VERSION
    assert b"v13.4.0-rc.1.zip" in instructions["docs/V134.md"]


@pytest.mark.parametrize(
    ("page", "current", "outdated"),
    [
        ("docs/ENGINEERING129.md", GUIDE, "V134.md"),
        ("docs/PUBLICATION.md", RELEASE, "Release-Intelligence-v14.4.0-rc.1"),
        ("docs/VERIFY.md", "#before-publication", "#old-section"),
        ("docs/README.md", "START_HERE.md", "README.md"),
        ("README.md", str(scorecard.RELATIVE), "evaluation/v14.4/verification.json"),
        (
            "docs/VERIFICATION11.md",
            str(scorecard.CASES),
            "evaluation/v14.4/executions.json",
        ),
        ("docs/" + GUIDE, "scripts/check_executions.py", "scripts/previous.py"),
        ("docs/" + GUIDE, "archive=.local/releases/", "archive=.old/releases/"),
        ("docs/" + GUIDE, RELEASE.split("Intelligence-")[1], "v14.4.0-rc.1"),
    ],
)
def test_stale_instruction_is_rejected(instructions, page, current, outdated):
    assert current.encode() in instructions[page]
    instructions[page] = instructions[page].replace(
        current.encode(), outdated.encode(), 1
    )
    with pytest.raises(ValueError, match="release"):
        documentation.release_instructions(instructions, RELEASE)


@pytest.mark.parametrize(
    "stale",
    [
        "```sh\narchive=.local/releases/Release-Intelligence-v15.0.0-rc.0.zip\n```",
        "```sh\npython3 scripts/check_executions.py evaluation/v14.4/executions.json\n```",
        "[Deploy](V144.md#before-publication)",
        "[Deploy](%56144.md#before-publication)",
        "[Rebuild](V134.md#rebuild-the-candidate)",
    ],
)
def test_extra_stale_commands_and_links_are_detected(instructions, stale):
    instructions["docs/VERIFY.md"] += ("\n" + stale + "\n").encode()
    with pytest.raises(ValueError, match="Outdated release"):
        documentation.release_instructions(instructions, RELEASE)


def test_fenced_link_does_not_count_as_navigation(instructions):
    name = "docs/ENGINEERING129.md"
    link = (GUIDE + "#rebuild-the-candidate").encode()
    instructions[name] = instructions[name].replace(link, b"missing.md")
    instructions[name] += b"\n```md\n[Rebuild](" + link + b")\n```\n"
    with pytest.raises(ValueError, match="release link"):
        documentation.release_instructions(instructions, RELEASE)


def test_detect_missing_guide(instructions):
    del instructions["docs/" + GUIDE]
    with pytest.raises(ValueError, match="Missing release instructions"):
        documentation.release_instructions(instructions, RELEASE)


@pytest.mark.parametrize(
    "name", ["", "v15.0", "Release-Intelligence-v15.0.0-rc.1/extra"]
)
def test_unrecognized_release_names_are_rejected(name):
    with pytest.raises(ValueError, match="Invalid release identifier"):
        documentation.edition(name)

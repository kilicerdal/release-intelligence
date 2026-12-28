"""Tie the introductory examples to the same inputs a reader can download."""

import hashlib
import io
import json
import re
import zipfile
from pathlib import Path

from scripts import regression129, regression_replay

ROOT = Path(__file__).resolve().parents[1]
README = (ROOT / "README.md").read_text()
GUIDE = (ROOT / "docs/START_HERE.md").read_text()
ORIGINAL = "evaluation/v12.11/rebate/RebateTest.java"
EXPANDED = "evaluation/v15.0/rebate/RebateTest.java"
RESULT = json.loads((ROOT / "evaluation/v12.11/rebate.json").read_bytes())
STUDY = json.loads((ROOT / "evaluation/v13.3/strength.json").read_bytes())["cases"][
    "REBATE-7"
]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def test_published_java_files_and_line_links_open_the_generated_assertion():
    with zipfile.ZipFile(io.BytesIO(regression129.package())) as packet:
        original = packet.read("rebate/RebateTest.java")
        expanded = packet.read("rebate/generated/RebateTest.java")
    assert original == (ROOT / ORIGINAL).read_bytes()
    assert expanded == (ROOT / EXPANDED).read_bytes()
    for page in (README, GUIDE):
        assert ORIGINAL in page
        anchor = re.search(re.escape(EXPANDED) + r"#L(\d+)-L(\d+)\)", page)
        assert anchor, "Link to the added method, including the assertion"
        start, end = map(int, anchor.groups())
        selected = expanded.decode().splitlines(keepends=True)[start - 1 : end]
        assert "".join(selected) == RESULT["generated"]
    snippets = re.findall(r"^```java\n(.*?)^```$", README, re.MULTILINE | re.DOTALL)
    assert RESULT["generated"] in snippets
    assert digest(RESULT["generated"].encode()) == RESULT["generatedSha256"]
    _, original_run, _, regression, repair = RESULT["runs"]
    assert original_run["revision"] == regression["revision"]
    assert regression["testSourceSha256"] == repair["testSourceSha256"]
    assert regression["revision"][:12] in GUIDE
    assert repair["testSourceSha256"][:12] in GUIDE
    for row in RESULT["runs"]:
        source = expanded if row["assertion"] else original
        assert digest(source) == row["testSourceSha256"]


def test_removing_only_the_assertion_preserves_the_wrong_observation():
    strong, weak = STUDY["strong"], STUDY["weak"]
    before = strong["method"].splitlines(keepends=True)
    after = weak["method"].splitlines(keepends=True)
    assert len(before) == len(after) + 1
    assert after == [line for line in before if "assertEquals(" not in line]
    assert strong["method"] == RESULT["generated"]
    assert "System.out.println(" in weak["method"]
    expanded = (ROOT / EXPANDED).read_text()
    weakened = expanded.replace(strong["method"], weak["method"])
    assert digest(weakened.encode()) == weak["testSourceSha256"]
    for checked, unchecked in zip(strong["runs"], weak["runs"], strict=True):
        assert checked["revision"] == unchecked["revision"]
        assert checked["actual"] == unchecked["actual"]
        assert unchecked["passed"] == 3 and unchecked["failed"] == 0
        assert checked["failed"] == int(
            checked["actual"] != regression_replay.REBATE.expected
        )


def test_introduction_distinguishes_reviewer_advice_from_recorded_enforcement():
    section = README.split("## A one-cent regression")[1].split("\n## ")[0]
    rows = [
        [cell.strip() for cell in line.strip("|").split("|")]
        for line in section.splitlines()
        if line.startswith("|")
    ][2:]
    assert len(rows) == 4
    weak = rows.pop(1)
    observed = STUDY["weak"]["runs"][1]
    assert weak[1] == f"{observed['passed']} of 3 passed"
    assert "Hold" in weak[2] and f"{observed['actual']}¢" in weak[2]
    assert "No CLI run" in weak[3]
    records = [r for r in RESULT["runs"] if r["id"] in regression_replay.REVIEWED]
    for (_, junit, advice, cli), record, recommendation in zip(
        rows, records, ["Hold", "Block", "Review"], strict=True
    ):
        result = record["diagnostic"]
        count = len(record["tests"])
        assert junit == (
            f"{record['failed']} of {count} failed"
            if record["failed"]
            else f"{record['passed']} of {count} passed"
        )
        assert recommendation in advice
        assert result["decision"] in cli and f"exit {result['exitCode']}" in cli


def test_starter_receipt_links_the_original_reply_to_its_independent_calculation():
    data = ROOT / "evaluation/v14.3"

    def locate(name):
        rows = json.loads((data / name).read_bytes())
        (row,) = [r for r in rows if r["id"] == "R29911"]
        return row

    card, reply = locate("prompts.json"), locate("first-replies.json")
    key = json.loads((data / "answers.json").read_bytes())[card["id"]]
    decision = json.loads(reply["raw"])
    assert digest(card["prompt"].encode()) == reply["promptSha256"]
    assert card["program"] == card["test"] != key["expected"]
    assert decision["action"] == "PASS" and key["answer"] == "HOLD"
    assert card["id"] in GUIDE and f"{decision['confidence']}% confidence" in GUIDE
    for charge in [card["program"], key["expected"]]:
        assert f"${charge / 100:.2f}" in GUIDE

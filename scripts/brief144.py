"""Create the optional one-page executive case study with ReportLab."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "showcase/Release-Intelligence-v14.4.pdf"


def facts():
    def load(name):
        return json.loads((ROOT / "evaluation" / name).read_text())

    rebate = load("v12.11/rebate.json")["runs"]
    sweep = load("v13.3/strength.json")["cases"]["REBATE-7"]["sweep"]
    assertion = rebate[3]["assertion"]
    results = load("v14.3/report.json")["summary"]
    if (
        rebate[1]["boundary"],
        assertion["expected"],
        assertion["actual"],
        sweep["observations"],
        sweep["candidate"],
        sweep["repair"],
        results["size"],
    ) != ("missing", 11, 10, 10001, 500, 0, 120):
        raise ValueError("Update the study narrative for the new evidence")
    return results


def main():
    from reportlab.lib.colors import HexColor
    from reportlab.pdfgen.canvas import Canvas

    info = facts()
    c = Canvas(str(OUT), pagesize=(612, 792), invariant=1, pageCompression=1)
    c.setTitle("Release Intelligence | A one-cent regression")
    c.setAuthor("Erdal Kilic")
    ink, muted, teal, pale, white = (
        "#102B3F",
        "#3C576C",
        "#00675D",
        "#E7F4F0",
        "#FFFFFF",
    )

    def box(x, y, w, h, color, r=0):
        c.setFillColor(HexColor(color))
        c.roundRect(x, 792 - y - h, w, h, r, stroke=0, fill=1)

    def line(x, y, message, size=11, color=ink, bold=False, right=570):
        font = "Helvetica-Bold" if bold else "Helvetica"
        if x + c.stringWidth(message, font, size) > right:
            raise ValueError("Text overflow: " + message)
        c.setFont(font, size)
        c.setFillColor(HexColor(color))
        c.drawString(x, 792 - y, message)

    def section(y, n, title):
        line(42, y, n, 11, teal, True)
        line(68, y, title, 16, ink, True)

    box(0, 0, 612, 155, ink)
    box(42, 28, 25, 4, "#71E5C9")
    line(
        77,
        34,
        "RELEASE INTELLIGENCE     /     ENGINEERING CASE STUDY",
        10,
        "#91EFDB",
        True,
    )
    line(42, 80, "Two tests passed. A customer lost a cent.", 26, white, True)
    line(
        42,
        111,
        "I traced a Java rounding change to a missing assertion, reproduced the underpayment",
        12,
        "#D4E7F0",
    )
    line(
        42,
        130,
        "and checked the repair against every whole-cent purchase from $0 to $100.",
        12,
        "#D4E7F0",
    )
    section(190, "01", "What slipped through the build?")
    line(
        42,
        213,
        "The contract required a 10% rebate with half-cent ties rounded up. The changed code used",
    )
    line(
        42,
        229,
        "half-even rounding. Purchases at $1.04 and $1.06 passed. A $1.05 purchase paid 10¢ instead of 11¢.",
    )
    box(42, 249, 528, 81, pale, 10)
    for x, value, desc in [
        (58, "10,001", "Amounts per revision"),
        (240, "500", "Errors after change"),
        (421, "0", "Wrong after repair"),
    ]:
        line(x, 286, value, 25, teal, True)
        line(x, 307, desc, 10, ink, True)
    line(
        42,
        352,
        "I removed the assertion and all three named tests passed despite the wrong value. Restoring the",
    )
    line(
        42,
        368,
        "assertion caught the defect. The same test then passed on the original and repaired revisions.",
    )
    section(408, "02", "What did the model add?")
    line(
        42,
        431,
        "I tested 120 fresh synthetic receipts with local Qwen 3.5 27B. Each first reply was scored against",
    )
    line(
        42,
        447,
        "a separate answer key. An unsafe pass approves a bad charge. A false hold delays a valid one.",
    )
    xs = [53, 244, 320, 417, 509]
    box(42, 461, 528, 25, ink, 4)
    for x, label in zip(
        xs,
        ["Review method", "Correct", "Unsafe pass", "False hold", "Invalid"],
        strict=True,
    ):
        line(x, 478, label, 10, white, True)
    for i, (name, key) in enumerate(
        [
            ("Program and test agree", "agreement"),
            ("Qwen 3.5 27B", "qwen"),
            ("Independent calculation", "control"),
        ]
    ):
        row = info["methods"][key]
        y = 486 + i * 26
        if i != 1:
            box(42, y, 528, 26, "#F0F5F8")
        line(53, y + 17, name, 10.5, ink, i == 1)
        for x, k in zip(
            xs[1:], ["correct", "falsePass", "falseHold", "invalid"], strict=True
        ):
            line(x, y + 17, str(row[k]), 11, ink, i == 1)
    line(
        48,
        578,
        "All 18 model errors were approvals at 100% stated confidence. Each missed a shared mistake.",
        10,
        teal,
        True,
    )
    box(42, 590, 528, 108, pale, 10)
    line(58, 610, "RELEASE RECOMMENDATION", 10, teal, True)
    line(58, 635, "Block the underpayment. Review the verified repair.", 16, ink, True)
    line(
        58,
        657,
        "Require a failing example and a passing repair on the same test. Check the source of the",
        11,
    )
    line(
        58,
        674,
        "results before sign-off. Keep AI advice separate from the deterministic checks.",
        11,
    )
    line(
        42,
        722,
        "The cases are synthetic. Results apply to these inputs and provide no production guarantee.",
        10,
        muted,
    )
    box(42, 738, 528, 1, "#CADAE2")
    line(42, 758, "Erdal Kilic    /    Independent SDET project", 10, ink, True)
    line(419, 758, "Release Intelligence    v14.4", 10, teal, True)
    c.showPage()
    c.save()


if __name__ == "__main__":
    main()

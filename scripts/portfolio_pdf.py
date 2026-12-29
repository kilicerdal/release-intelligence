"""Build the interview handout with ReportLab 4.4.10, or verify it without dependencies."""

import argparse
import hashlib
import io
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "app/portfolio/Portfolio.pdf"
REPO = "https://github.com/kilicerdal/release-intelligence"
DEMO = "https://kilicerdal.github.io/release-intelligence/"
INK, COPY, TEAL, LINE = "#102F43", "#304E63", "#00665B", "#C3D5DD"
WHITE, MINT = "#FFFFFF", "#87EBD3"
NORMAL, BOLD = "Helvetica", "Helvetica-Bold"


def read(name):
    return json.loads((ROOT / "evaluation" / name).read_bytes())


def facts():
    rebate = read("v12.11/rebate.json")["runs"]
    study = read("v13.3/strength.json")["cases"]["REBATE-7"]
    weak, sweep = study["weak"]["runs"][1], study["sweep"]
    rows = read("v14.3/report.json")["rows"]
    shared = [row for row in rows if row["arm"] == "shared"]
    published = read("publication/release.json")
    run = published["runs"]["main"]
    summary = read("publication/main-summary.json")
    if (
        rebate[1]["boundary"] != "missing"
        or (rebate[1]["passed"], weak["passed"], weak["actual"]) != (2, 3, 10)
        or (rebate[3]["failed"], rebate[4]["passed"]) != (1, 3)
        or (rebate[3]["assertion"]["expected"], rebate[3]["assertion"]["actual"])
        != (11, 10)
        or (sweep["candidate"], sweep["repair"], sweep["observations"])
        != (500, 0, 10001)
        or (len(rows), len(shared), sum(row["qwen"] == "PASS" for row in shared))
        != (120, 20, 18)
        or summary["commit"] != run["commit"]
        or summary["runs"]["ci"]["passed"] != 2871
        or published["tag"] != "v15.0.0"
    ):
        raise ValueError("The source evidence no longer supports the portfolio")
    return run["id"]


def render():
    from reportlab.lib.colors import HexColor
    from reportlab.lib.utils import simpleSplit
    from reportlab.pdfgen.canvas import Canvas

    run_id = facts()
    buf = io.BytesIO()
    c = Canvas(buf, pagesize=(612, 792), invariant=1, pageCompression=1)
    c.setAuthor("Erdal Kilic")
    c.setTitle("Release Intelligence | Erdal Kilic | Engineering portfolio")
    c.setCreator("Release Intelligence")
    c.setSubject(
        "Independent SDET project. Release evidence, testing and AI evaluation."
    )

    def text(x, y, label, size=11, font=NORMAL, color=INK, width=None):
        if c.stringWidth(label, font, size) > (width or (570 - x)):
            raise ValueError(f"Line exceeds column: {label}")
        c.setFillColor(HexColor(color))
        c.setFont(font, size)
        c.drawString(x, y, label)

    def body(x, y, copy, width=526, size=11, lines=2, color=COPY):
        rows = simpleSplit(copy, NORMAL, size, width)
        if len(rows) > lines:
            raise ValueError(copy)
        for i, row in enumerate(rows):
            text(x, y - i * (size + 4), row, size, NORMAL, color, width)

    def line(x, y, end, top, color=LINE):
        c.setStrokeColor(HexColor(color))
        c.setLineWidth(0.7)
        c.line(x, y, end, top)

    def link(x, y, label, url):
        width = c.stringWidth(label, BOLD, 10.5)
        text(x, y, label, 10.5, BOLD, TEAL)
        line(x, y - 2, x + width, y - 2, TEAL)
        c.linkURL(url, (x, y - 5, x + width, y + 12), relative=0)

    def heading(y, number, label):
        text(42, y + 1, number, 11, BOLD, TEAL)
        text(70, y, label, 16, BOLD)

    # Keep names and links legible on a printed US Letter page.
    c.setFillColor(HexColor(INK))
    c.rect(0, 636, 612, 156, stroke=0, fill=1)
    text(42, 754, "ERDAL KILIC    /    SENIOR SDET", 10.5, BOLD, MINT)
    text(373, 754, "INDEPENDENT ENGINEERING PROJECT", 9.6, BOLD, WHITE)
    text(41, 706, "Release Intelligence", 36, BOLD, WHITE)
    body(
        43,
        678,
        "I built a release review tool that connects code changes to customer requirements, checks which tests ran and shows where a passing build can still hide a defect.",
        size=12,
        color=WHITE,
    )
    heading(602, "01", "The one-cent mistake a passing build missed")
    body(
        42,
        579,
        "A synthetic Java service promised a 10% rebate with half-cent ties rounded up. Tests at $1.04 and $1.06 passed. At $1.05, the service paid 10 cents instead of 11.",
    )
    c.setFillColor(HexColor("#EAF3F5"))
    c.roundRect(42, 498, 528, 44, 6, stroke=0, fill=1)
    for x, label in [
        (55, "EXPERIMENT"),
        (247, "JUNIT RESULT"),
        (369, "WHAT I LEARNED"),
    ]:
        text(x, 515, label, 9.4, BOLD, TEAL)
    for i, (action, outcome, note) in enumerate(
        [
            ("Run the original tests", "2 of 2 passed", "Neither checked the tie."),
            (
                "Print the result at $1.05",
                "3 of 3 passed",
                "The test printed 10 without checking.",
            ),
            (
                "Assert the required 11 cents",
                "1 of 3 failed",
                "The test exposed the underpayment.",
            ),
            (
                "Repair the rounding rule",
                "3 of 3 passed",
                "The same assertion now passed.",
            ),
        ]
    ):
        y = 479 - 28 * i
        text(55, y, action, 10.7, NORMAL, INK, 186)
        text(247, y, outcome, 10.7, BOLD, "#93400C" if i == 2 else INK, 116)
        text(369, y, note, 10.5, NORMAL, COPY, 199)
        line(42, y - 10, 570, y - 10)
    text(42, 367, "500 to 0", 20, BOLD, TEAL)
    text(42, 353, "MISMATCHES", 9, BOLD, TEAL)
    body(
        146,
        370,
        "I checked all 10,001 whole-cent prices from $0 to $100 against the written rule. The repair eliminated every mismatch in that range.",
        width=422,
    )
    line(42, 337, 570, 337)
    heading(310, "02", "How I review a release")
    body(
        42,
        288,
        "A Python CLI maps changed paths to required tests and checks their identities in JUnit XML. I compare the report with the runner outcome. A passing report alone cannot approve deployment.",
    )
    body(
        42,
        247,
        "I held PR #9 after WebKit timed out waiting for a warning. I investigated how keyboard focus could erase the first edit and reran the checks. The v15.0.0 main build passed 2,871 test executions.",
        lines=3,
    )
    line(42, 198, 570, 198)
    heading(171, "03", "Where I draw the line with AI")
    body(
        42,
        149,
        "In a study of 120 synthetic bills, a local Qwen model approved 18 of 20 errors shared by a program and its tests. I use AI to suggest cases and an independent calculation to check expected amounts.",
        lines=3,
    )
    text(
        42,
        94,
        "Java   /   Python   /   TypeScript   /   Playwright   /   PostgreSQL   /   Docker   /   GitHub Actions",
        10.4,
        BOLD,
        INK,
    )
    line(42, 78, 570, 78)
    link(42, 54, "Try the challenge", DEMO + "#case-review")
    link(163, 54, "Explore the portfolio", DEMO + "#portfolio")
    link(302, 54, "Inspect PR #9", REPO + "/pull/9")
    link(405, 54, "Check the run", REPO + "/actions/runs/" + str(run_id))
    link(509, 54, "View code", REPO)
    text(42, 29, "github.com/kilicerdal/release-intelligence", 10.5, NORMAL, COPY)
    text(485, 29, "Erdal Kilic", 10.5, BOLD, INK)
    c.showPage()
    c.save()
    return buf.getvalue()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Rebuild the packaged PDF")
    args = parser.parse_args()
    if args.write:
        OUTPUT.write_bytes(render())
    else:
        facts()
        if (
            hashlib.sha256(OUTPUT.read_bytes()).hexdigest()
            != "44febc3321d767f764dc6f790049abba6a404e51fa9f92dcd2a88bd55919045e"
        ):
            raise SystemExit(
                "Portfolio PDF changed. Rebuild and review its evidence, layout and links."
            )
    print("Engineering portfolio · rebate, AI study and published CI evidence verified")

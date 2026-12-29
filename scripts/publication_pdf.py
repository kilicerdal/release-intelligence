"""Rebuild the fixed publication brief with ReportLab 4.4.10. Optional authoring tool."""

import json
from pathlib import Path

from reportlab.lib.colors import HexColor
from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen.canvas import Canvas

ROOT = Path(__file__).resolve().parents[1]
PDF = ROOT / "app/publication/Release-review.pdf"
INFO = json.loads((ROOT / "evaluation/publication/release.json").read_bytes())
POLICY = json.loads((ROOT / "evaluation/policy-comparison.json").read_bytes())
REPO = "https://github.com/" + POLICY["repository"]
RUN = REPO + "/actions/runs/"
INK, COPY, SEA, MINT, LINE = "#102F43", "#36546A", "#006657", "#8CECD3", "#C9DBDF"
BOLD, NORMAL, MONO = "Helvetica-Bold", "Helvetica", "Courier"


def render():
    c = Canvas(str(PDF), pagesize=(612, 792), invariant=1, pageCompression=1)
    c.setAuthor("Erdal Kilic")
    c.setTitle("How Release Intelligence reviewed its own release")
    c.setSubject("Pull request 9, the WebKit investigation and the v15.0.0 publication")
    c.setCreator("Release Intelligence")

    def text(x, y, value, size=11, font=NORMAL, color=INK, width=None):
        if width and c.stringWidth(value, font, size) > width:
            raise ValueError(value)
        c.setFillColor(HexColor(color))
        c.setFont(font, size)
        c.drawString(x, y, value)

    def body(x, y, copy, width=391, lines=4):
        rows = simpleSplit(copy, NORMAL, 11, width)
        if len(rows) > lines:
            raise ValueError(copy)
        for i, row in enumerate(rows):
            text(x, y - 15 * i, row, 11, NORMAL, COPY)

    def rule(y):
        c.setStrokeColor(HexColor(LINE))
        c.setLineWidth(0.8)
        c.line(44, y, 568, y)

    def link(x, y, label, url):
        width = c.stringWidth(label, BOLD, 10)
        text(x, y, label, 10, BOLD, SEA)
        c.setStrokeColor(HexColor(SEA))
        c.line(x, y - 2, x + width, y - 2)
        c.linkURL(url, (x, y - 4, x + width, y + 11), relative=0)

    def frame(page, kicker, title, subtitle):
        text(
            44,
            750,
            "RELEASE INTELLIGENCE    /    ENGINEERING CASE STUDY",
            10,
            BOLD,
            SEA,
        )
        text(484, 750, f"0{page}   /   02", 10, MONO)
        rule(736)
        text(44, 706, kicker, 10, BOLD, SEA)
        text(44, 666, title, 30, BOLD, INK, 524)
        body(44, 639, subtitle, 518, 3)
        rule(62)
        text(44, 39, "Erdal Kilic   /   Independent SDET project", 10, BOLD)
        link(
            409, 39, "View the published release", REPO + "/releases/tag/" + INFO["tag"]
        )

    def row(y, label, title, detail):
        rule(y + 22)
        text(44, y, label, 10, BOLD, SEA, 105)
        text(164, y, title, 14, BOLD, INK, 403)
        body(164, y - 19, detail)

    frame(
        1,
        "PR #9     /     28 DECEMBER 2026",
        "Would I ship my own build?",
        "The proposed release passed its Python and Java suites. Then a phone-sized WebKit test timed out waiting for a missing-evidence warning. I held the release and investigated the first edit.",
    )
    c.setFillColor(HexColor(INK))
    c.roundRect(44, 494, 524, 94, 11, fill=1, stroke=0)
    for x, title, value in [
        (62, "FIRST RUN", "1 timeout"),
        (230, "FOCUS REPLAY", "24 of 24 passed"),
        (408, "MERGED BUILD", "2,871 passed"),
    ]:
        text(x, 558, title, 9, BOLD, MINT)
        text(x, 525, value, 19, BOLD, "#FFFFFF")
    row(
        449,
        "01   OBSERVE",
        "One of 701 Playwright checks failed",
        "The timeout pointed to the final warning in the JUnit intake flow. It identified the symptom. The job did not capture the steps that led to it.",
    )
    row(
        354,
        "02   ISOLATE",
        "Focus moved just before typing",
        "I selected the Repository field as soon as it became editable. A delayed callback moved focus back to the heading in Chromium, Firefox and WebKit. This reproduced a real defect, though the original timeout could have had another cause.",
    )
    row(
        243,
        "03   REPAIR",
        "Keep the first edit",
        "I moved heading focus into navigation. The regression test checks focus, typed text, submitted mapping, API response and visible warning. Eight repeats per browser passed.",
    )
    row(
        149,
        "04   RETEST",
        "Separate the unresolved observation",
        "A different WebKit queue timeout did not recur in 30 isolated runs. The stronger test checks the query, response and linked review ID. It passed 30 repeats. The initial cause remains open.",
    )
    link(44, 78, "Initial failure", RUN + INFO["firstRun"])
    link(164, 78, "Focus fix", REPO + "/commit/" + INFO["fixCommit"])
    link(268, 78, "Queue test", REPO + "/commit/" + INFO["runs"]["proposal"]["commit"])
    link(408, 78, "Pull request #9", REPO + "/pull/9")
    c.showPage()

    frame(
        2,
        "EVIDENCE     /     V15.0.0",
        "What made the release credible?",
        "An installation stalled during the first attempt on the final revision. I restarted the whole workflow on fresh runners so verification and recovery would share an attempt.",
    )
    row(
        575,
        "01   PROPOSAL",
        "Branch, merge and recovery agreed",
        "The proposed branch and its merge each passed 2,871 executions. The container check built and restarted the application and confirmed that a saved assessment survived. These runs overlap.",
    )
    row(
        482,
        "02   MAIN",
        "Test the actual merged commit",
        "The push to main passed 2,156 Python, 14 Java and 701 Playwright executions. The recovery record matched the commit, workflow and attempt. The release ZIP matched all 1,220 staged files.",
    )
    row(
        388,
        "03   DELIVERY",
        "Check the visitor's copy",
        "The preview and live site matched the reviewed HTML. I checked the corrected decision, saved note, exported report and five direct links. All 13 downloaded files matched their approved copies.",
    )
    c.setFillColor(HexColor("#E6F7F2"))
    c.roundRect(44, 165, 524, 152, 11, fill=1, stroke=0)
    text(
        61, 292, "FOLLOW-UP EXPERIMENT    /    EIGHT HISTORICAL PROPOSALS", 9, BOLD, SEA
    )
    text(61, 264, "What changes if dependencies require a restart?", 17, BOLD, INK, 490)
    results = POLICY["proposals"]
    for i, (label, rule_name) in enumerate(
        [("Published rule", "before"), ("Proposed rule", "after")]
    ):
        blocked = sum(p[rule_name]["decision"] == "BLOCK" for p in results)
        text(
            61 + i * 248,
            237,
            f"{label}     {blocked} block  /  {len(results) - blocked} review",
            12,
            BOLD,
            SEA,
        )
    body(
        61,
        213,
        "Only proposal #6 changes. Its dependency files feed the Docker build. The archived run lacked image evidence. The stricter rule blocks a decision until a container check runs. It does not establish a broken image.",
        485,
        3,
    )
    text(44, 137, "Published commit", 10, BOLD)
    text(157, 137, INFO["commit"], 10, MONO, COPY)
    text(44, 115, "HTML SHA-256", 10, BOLD)
    text(157, 115, INFO["html"], 9.6, MONO, COPY, 411)
    link(44, 81, "PR checks", RUN + INFO["runs"]["proposal"]["id"] + "/attempts/2")
    link(164, 81, "Main checks", RUN + INFO["runs"]["main"]["id"])
    link(283, 81, "Pages verification", RUN + INFO["pages"])
    link(
        435,
        81,
        "Demo challenge",
        "https://kilicerdal.github.io/release-intelligence/#case-review",
    )
    c.showPage()
    c.save()


if __name__ == "__main__":
    render()

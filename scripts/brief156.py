"""Render the one-page WebKit investigation from the controlled replay."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "showcase/Release-Intelligence-v15.0.0.pdf"
REPLAY = ROOT / "evaluation/launch/payment-focus.json"
REPO = "https://github.com/kilicerdal/release-intelligence"


def facts():
    record = json.loads(REPLAY.read_bytes())
    before, after = record["before"], record["after"]
    if (
        record["engine"] != "webkit"
        or (before["input"], after["input"]) != ("25.00", "333.33")
        or before["focus"] != ["payment", "panel"]
        or after["focus"] != ["panel", "payment"]
        or [r["status"] for r in after["rows"]] != ["504", "504", "504", "409"]
        or [r["balance"] for r in before["rows"]]
        != ["$975.00", "$950.00", "$925.00", "$900.00"]
        or [r["balance"] for r in after["rows"]]
        != ["$666.67", "$333.34", "$0.01", "$0.01"]
        or after["settled"] != "$666.67"
    ):
        raise ValueError("The case study must be reviewed against the new replay")
    return before, after


def main():
    from reportlab.lib.colors import HexColor
    from reportlab.pdfgen.canvas import Canvas

    before, after = facts()
    c = Canvas(str(OUT), pagesize=(612, 792), invariant=1, pageCompression=1)
    c.setTitle("Release Intelligence | The payment field that lost focus")
    c.setAuthor("Erdal Kilic")
    c.setSubject(
        "WebKit regression in a local simulator with synthetic payments | v15.0.0"
    )
    ink, body, green, pale = "#0B293B", "#354F60", "#00675A", "#E3F6EF"
    white, mint, orange = "#FFFFFF", "#94EFDC", "#924811"

    def rect(x, y, w, h, color, radius=0):
        c.setFillColor(HexColor(color))
        c.roundRect(x, 792 - y - h, w, h, radius, fill=1, stroke=0)

    def line(x, y, txt, size=11.5, color=body, font="Helvetica", width=None):
        c.setFillColor(HexColor(color))
        c.setFont(font, size)
        if c.stringWidth(txt, font, size) > (width if width else 574 - x):
            raise ValueError(f"Text crosses the column at {y}: {txt}")
        c.drawString(x, 792 - y, txt)

    bold = "Helvetica-Bold"
    rect(0, 0, 612, 169, ink)
    rect(40, 27, 17, 4, mint, 2)
    rect(40, 34, 12, 4, mint, 2)
    rect(40, 41, 7, 4, mint, 2)
    line(67, 40, "RELEASE INTELLIGENCE    /    WEBKIT CASE STUDY", 10, mint, bold)
    line(480, 40, "v15.0.0", 11, white, bold)
    line(40, 76, "The payment field that lost focus", 30, white, bold)
    line(
        40,
        101,
        "Controlled browser replay   /   Synthetic payments   /   No money moved",
        11,
        mint,
        bold,
    )
    line(
        40,
        130,
        "I entered $333.33 in the simulator. WebKit kept $25.00. The balance looked plausible,",
        12,
        white,
    )
    line(
        40,
        147,
        "so checking the final number alone would have left the cause unexplained.",
        12,
        white,
    )

    line(40, 199, "01    THE EXPERIMENT", 10, green, bold)
    line(40, 223, "Change only when the panel takes focus", 19, ink, bold)
    line(
        40,
        245,
        "I selected the payment field as soon as it appeared. In the old sequence, a delayed focus",
    )
    line(
        40,
        261,
        "change interrupted typing. The fix commits the panel and focuses it before the first edit.",
    )

    for start, data, title, color, shade in (
        (40, before, "BEFORE    /    DEFERRED", orange, "#FFF2E3"),
        (312, after, "AFTER    /    SYNCHRONOUS", green, pale),
    ):
        rect(start, 278, 260, 100, shade, 10)
        x = start + 16
        line(x, 301, title, 10, color, bold, 227)
        line(x, 332, "$" + data["input"], 25, ink, bold)
        line(
            x,
            358,
            "Last focus   /   "
            + ("Payment field" if data["ready"] else "Surrounding panel"),
            11,
            color,
            bold,
            227,
        )

    line(40, 409, "02    WHY THE BALANCES DIFFER", 10, green, bold)
    line(
        40,
        431,
        "The faulty build can debit the same payment on a retry. Both runs start with $1,000.",
    )
    line(
        40,
        447,
        "The first three replies time out. The fourth request exposes the difference.",
    )
    rect(40, 463, 532, 26, ink, 5)
    for x, title in zip(
        (51, 221, 308, 395, 482),
        ("Faulty build", "Attempt 1", "Attempt 2", "Attempt 3", "Attempt 4"),
        strict=True,
    ):
        line(x, 480, title, 10, white, bold)
    for i, (data, label, color) in enumerate(
        ((before, "Before the UI fix", orange), (after, "After the UI fix", green))
    ):
        y = 508 + 28 * i
        line(51, y, label, 11, ink, bold)
        for n, entry in enumerate(data["rows"]):
            line(
                221 + n * 87,
                y,
                entry["balance"],
                11,
                color if n == 3 else ink,
                bold if n == 3 else "Helvetica",
            )
        rect(40, y + 9, 532, 0.7, "#CBDDE3")
    line(
        40,
        565,
        "The fourth $333.33 debit was rejected. The one cent left in the faulty build confirms the",
    )
    line(
        40,
        581,
        "replay used the intended amount. It also exposes the duplicate debits.",
    )
    rect(40, 599, 532, 52, pale, 8)
    line(55, 620, "Safe comparison", 11, green, bold)
    line(
        55,
        637,
        "One payment ID, one debit. Retries leave the balance unchanged.",
        11,
        ink,
    )
    line(466, 633, after["settled"], 21, green, bold, 93)

    line(40, 681, "03    REPRODUCE IT", 10, green, bold)
    line(
        40,
        702,
        "After setup, run the WebKit comparison. The test checks focus, input and balances.",
    )
    line(40, 722, "node scripts/focus_replay.cjs", 11, ink, "Courier-Bold")
    rect(40, 740, 532, 1, "#CBDDE3")
    line(40, 761, "Erdal Kilic   /   Independent SDET project", 10.5, ink, bold)
    line(390, 761, "Open the project on GitHub", 10.5, green, bold)
    c.linkURL(REPO, (390, 26, 552, 44), relative=0, thickness=0)
    c.showPage()
    c.save()


if __name__ == "__main__":
    main()

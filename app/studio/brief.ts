import { structure } from "./structure";
import { PDFDocument, StandardFonts, rgb } from "pdf-lib";
import {
  compare,
  replay,
  finding,
  money,
  names,
  variants,
  recommendations,
  type Decision,
  type Review,
  type Scenario,
} from "./model";

type Brief = {
  decision: Decision | null;
  review: Review;
  scenario: Scenario;
  scores: { name: string; score: number }[];
  played: number;
};
export async function buildBrief({
  decision,
  review,
  scenario,
  scores,
  played,
}: Brief) {
  const file = await PDFDocument.create();
  const day = new Date().toISOString().slice(0, 10);
  file.setTitle("Northstar | Executive release brief");
  file.setAuthor("Release Intelligence");
  const regular = await file.embedFont(StandardFonts.Helvetica);
  const bold = await file.embedFont(StandardFonts.HelveticaBold);
  const page = file.addPage([612, 792]);
  const tags = structure(file, page);
  const navy = rgb(0.055, 0.16, 0.23),
    ink = rgb(0.08, 0.18, 0.26),
    muted = rgb(0.28, 0.37, 0.43),
    teal = rgb(0, 0.4, 0.39),
    green = rgb(0.55, 0.93, 0.81),
    amber = rgb(0.57, 0.25, 0.05),
    mist = rgb(0.939, 0.966, 0.974),
    white = rgb(1, 1, 1);
  const box = (
    x: number,
    y: number,
    width: number,
    height: number,
    color = mist,
  ) =>
    tags.artifact(() =>
      page.drawRectangle({ x, y: 792 - y - height, width, height, color }),
    );
  const text = (
    s: string,
    x: number,
    y: number,
    size = 10,
    color = ink,
    heavy = false,
    width = 572 - x,
    role: Parameters<typeof tags.mark>[0] = "P",
    parent?: Parameters<typeof tags.mark>[2],
  ) => {
    const font = heavy ? bold : regular;
    if (font.widthOfTextAtSize(s, size) > width + 0.5)
      throw Error("Content exceeds the PDF column");
    tags.mark(
      role,
      () => page.drawText(s, { x, y: 792 - y, size, color, font }),
      parent,
    );
  };
  const wrap = (s: string, y: number, max: number) => {
    let line = "";
    for (const word of s.split(" ")) {
      const candidate = (line + " " + word).trim();
      if (regular.widthOfTextAtSize(candidate, 11) > 526) {
        text(line, 42, y, 11);
        y += 16;
        line = word;
      } else line = candidate;
    }
    if (y > max) throw Error("Content exceeds the PDF section");
    text(line, 42, y, 11);
  };
  const label = (s: string, y: number) =>
    text(s, 42, y, 10, teal, true, undefined, "H2");
  const frames = compare(scenario),
    end = frames[frames.length - 1];
  box(0, 0, 612, 118, navy);
  box(42, 29, 14, 14, green);
  text("RELEASE INTELLIGENCE", 66, 40, 11, green, true);
  text(day + "  /  UTC", 474, 40, 10, white);
  text("Executive release brief", 40, 79, 29, white, true, undefined, "H1");
  text(
    "NORTHSTAR   /   SIMULATED PR #184   /   SETTLEMENT RETRY",
    42,
    101,
    9.5,
    white,
    true,
  );
  box(42, 140, 528, 70, rgb(1, 0.953, 0.885));
  text("POLICY STATUS", 56, 162, 9, amber, true);
  text("Needs review", 56, 188, 17, amber, true);
  text("REVIEWER RECOMMENDATION", 262, 162, 9, amber, true);
  text(review, 262, 188, 16, ink, true);
  label("01    /    BUSINESS RISK", 240);
  wrap(
    "All nine candidate tests passed. Three reached the changed line, but none covered a lost confirmation after debit. A separate $25 diagnostic ended at $950 instead of $975.",
    260,
    296,
  );
  text(
    "Open requirement   SET-104     |     One debit per payment ID, including retries",
    42,
    310,
    10,
    muted,
    true,
  );
  label("02    /    SCENARIO COMPARISON", 344);
  text(
    "Starting balance $1,000.00     /     Payment " +
      money(scenario.amount) +
      "     /     Lost responses requested " +
      scenario.lost,
    42,
    364,
    10,
    muted,
  );
  text(
    "Retry policy    " +
      (!scenario.lost
        ? "No timeout requested"
        : scenario.retry
          ? "Retry after a lost confirmation"
          : "Stop after first timeout"),
    42,
    381,
    10,
    muted,
  );
  box(42, 396, 528, 25, navy);
  const table = tags.container("Table");
  const headers = tags.container("TR", table);
  ["BUILD", "HTTP RESPONSES", "DEBITS", "BALANCE", "STATE"].forEach((s, i) =>
    text(
      s,
      [53, 163, 311, 385, 478][i],
      412,
      9,
      white,
      true,
      undefined,
      "TH",
      headers,
    ),
  );
  variants.forEach((key, i) => {
    const row = tags.container("TR", table);
    const f = end[i],
      top = 421 + i * 29;
    box(42, top, 528, 29, i % 2 === 0 ? mist : white);
    const codes = replay(scenario, key)
      .slice(1)
      .map((step) => step.status)
      .join(" / ");
    [names[key], codes, String(f.debits), money(f.balance), f.state].forEach(
      (s, j) =>
        text(
          s,
          [53, 163, 311, 385, 478][j],
          top + 19,
          10,
          j === 3 && f.balance !== end[2].balance ? amber : ink,
          j === 0 || j === 3,
          [102, 140, 65, 88, 90][j],
          "TD",
          row,
        ),
    );
  });
  const fact = finding(end);
  wrap(fact.title + ". " + fact.text, 531, 567);
  label("03    /    REVIEWER ACTION", 594);
  text(
    "Initial opinion    " + (decision ?? "No initial vote recorded"),
    42,
    614,
    10,
    muted,
    true,
  );
  wrap(recommendations[review], 636, 669);
  box(42, 690, 528, 42);
  text(
    played
      ? "PRACTICE   /   FAULTS EXPOSED IN " +
          played +
          (played === 1 ? " ROUND" : " ROUNDS")
      : "PRACTICE   /   NO ROUNDS PLAYED",
    54,
    707,
    9,
    teal,
    true,
  );
  text(
    played
      ? scores.map((s) => s.name + " " + s.score + "/" + played).join("       ")
      : "The optional test selection challenge is separate from the release decision.",
    54,
    722,
    10,
    ink,
  );
  text(
    "Browser simulation with synthetic data. No approval, production change or deployment.",
    42,
    756,
    9,
    muted,
  );
  text(
    "RELEASE INTELLIGENCE     /     7.0                                            EXECUTIVE SUMMARY     /     1 OF 1",
    42,
    774,
    8,
    teal,
    true,
  );
  return file.save({ useObjectStreams: false });
}

// Check the public examples against the underlying observations, offline.
const test = require("node:test");
const assert = require("node:assert/strict");
const { chromium, expect } = require("@playwright/test");
const { readFileSync } = require("node:fs");
const { resolve } = require("node:path");
const { pathToFileURL } = require("node:url");

const read = (file) => readFileSync(resolve(__dirname, "..", file), "utf8");
const { sweep } = require("../evaluation/v13.3/strength.json").cases[
  "REBATE-7"
];
const {
  purchaseCents,
  percent,
} = require("../evaluation/v12.11/rebate/contract.json");
const { before, after } = require("../evaluation/launch/payment-focus.json");
const { rows } = require("../evaluation/v14.3/report.json");
const { rain } = require("../app/ai-evaluation/evidence.json");
const candidate = require("../app/release.json");
const { version } = require("../evaluation/v15.0/verification.json");
const tag = version.replace("Release-Intelligence-", "");
const root = "https://kilicerdal.github.io/release-intelligence/#";
const routes = [
  "case-review",
  "one-minute",
  "portfolio",
  "payment-focus",
  "ai-evaluation",
];
const shared = rows.filter((r) => r.arm === "shared");
const approved = shared.filter((r) => r.qwen === "PASS");
const certain = rows.filter((r) => r.confidence === 100);
const correct = (data, method) =>
  data.filter((r) => r[method] === r.answer).length;
const [oldBalance, newBalance] = [before, after].map(
  (run) => run.rows.at(-1).balance,
);
const documents = {
  overview: read("README.md"),
  notes: read("docs/RELEASE15.md"),
  transcript: read("showcase/" + version + ".md"),
};
const display = (n) => n.toLocaleString("en-US");
const price = "$" + (purchaseCents / 100).toFixed(2);
const retained = "$" + before.input,
  intended = "$" + after.input;

function one(text, start) {
  const lines = text.split("\n").filter((line) => line.startsWith(start));
  assert.equal(
    lines.length,
    1,
    "Expected exactly one claim beginning with " + start,
  );
  return lines[0].replaceAll("**", "");
}
function figures(text, values) {
  // Keep order and units. A correct amount on the wrong side is still wrong.
  assert.deepEqual(
    text.match(/\$?\d+(?:,\d{3})*(?:\.\d+)?%?/g),
    values.map(String),
    text,
  );
}

function review({ overview, notes, transcript }) {
  for (const text of [overview, notes]) {
    // Ignore edition directories in link targets. The active recipes and
    // evidence paths are verified separately by documentation.py.
    const visible = text.replaceAll(/\]\([^)]+\)/g, "]");
    const versions = [
      ...new Set(visible.match(/\bv(?:15|16)\.\d+(?:\.\d+)?(?:-rc\.\d+)?/g)),
    ];
    assert.deepEqual(
      versions.sort(),
      text === overview ? [tag, candidate.tag] : [tag],
    );
    const links = new Set(
      [...text.matchAll(/\]\((https:\/\/[^)]+)\)/g)].map((m) => m[1]),
    );
    for (const id of routes)
      assert.ok(links.has(root + id), "Missing demo URL for " + id);
    const impact = one(text, text === overview ? "A Java rebate" : "At $");
    figures(impact, [
      ...(text === overview ? ["$1.04", "$1.06"] : []),
      price,
      "$0",
      "$100",
      display(sweep.candidate),
      display(sweep.observations),
      sweep.repair,
    ]);
    assert.ok(impact.includes("from $0 to $100"));
    assert.ok(
      impact.includes(
        display(sweep.candidate) +
          " of " +
          display(sweep.observations) +
          " prices",
      ),
    );
    assert.ok(impact.includes(sweep.repair + " mismatches"));
    assert.doesNotMatch(text, /\b(four|4) retries\b|the one price that/i);
  }
  figures(one(overview, "**A WebKit test").split("[")[0], [
    intended,
    retained,
    oldBalance,
    newBalance,
    after.settled,
  ]);
  const replay = one(notes, "- **Payment replay");
  assert.match(replay, /one initial request and three retries/);
  figures(replay, [oldBalance, newBalance, intended, after.settled]);
  const ai = one(overview, "**A separate billing");
  figures(ai, [
    "3.5",
    27,
    rows.length,
    correct(rows, "agreement"),
    correct(rows, "qwen"),
    approved.length,
    shared.length,
    "100%",
    correct(rows, "control"),
  ]);
  figures(one(notes, "- **[AI evaluation").split("In a separate study")[1], [
    rows.length,
    approved.length,
    shared.length,
  ]);
  const comparison = one(overview, "**Six first replies");
  for (const { name } of rain.participants)
    assert.ok(comparison.includes(name.split(" (")[0]), name);
  assert.match(comparison, /edit 7, four assistants correctly chose SAFE/);
  assert.match(comparison, /cannot rank the models/);
  figures(one(transcript, "Across "), [
    display(sweep.observations),
    sweep.candidate,
  ]);
  assert.match(one(transcript, "Across "), /zero differed after the repair/);
  figures(one(transcript, "The faulty build rejects"), [
    intended,
    after.settled,
  ]);
  figures(one(transcript, "Before the input fix"), [
    "$" + Number(before.input),
    oldBalance,
    newBalance,
  ]);
  figures(one(transcript, "Qwen gave"), [
    certain.length,
    "100%",
    correct(certain, "qwen"),
    approved.length,
  ]);
}

test("Current verification guides link the same film, transcript and case study", () => {
  const check = (text) => {
    const targets = [
      ...text.matchAll(
        /\]\((?:\.\.\/)?showcase\/(Release-Intelligence-[^)]+)\)/g,
      ),
    ];
    assert.deepEqual(targets.map((match) => match[1]).sort(), [
      version + ".md",
      version + ".mp4",
      version + ".pdf",
    ]);
  };
  const guide = read("docs/V160.md");
  check(documents.overview);
  check(guide);
  assert.throws(
    () =>
      check(guide.replace(version + ".pdf", "Release-Intelligence-v14.4.pdf")),
    assert.AssertionError,
  );
  for (const name of ["V160", "VERIFY", "VERIFICATION11", "PUBLICATION"]) {
    const current = read("docs/" + name + ".md");
    const archives = current.match(/Release-Intelligence-v[\d.]+[-\w.]*\.zip/g);
    assert.ok(archives?.length);
    assert.deepEqual(
      [...new Set(archives)],
      ["Release-Intelligence-v16.0.0.zip"],
    );
    assert.doesNotMatch(
      current,
      /evaluation\/v15\.0\/(verification|executions)\.json/,
    );
    assert.doesNotMatch(current, /\bv15\.(?!0\.0\b)\d+/);
  }
  assert.match(guide, /^# Release Intelligence · v16\.0\.0\n/);
  require("./release_readme.cjs").status(documents.overview);
});

test("Recount the whole-cent sweep, safe payment, model votes and confidence", () => {
  assert.equal(sweep.observations, 10001);
  let mismatches = 0;
  for (let cents = 0; cents < sweep.observations; cents++) {
    // For a half-cent tie, half-even underpays when the lower cent is even.
    if ((cents * percent) % 200 === 50) mismatches++;
  }
  assert.equal(sweep.candidate, mismatches);
  assert.equal(sweep.repair, 0);
  assert.equal(
    after.settled,
    "$" + ((100000 - Number(after.input.replace(".", ""))) / 100).toFixed(2),
  );
  assert.deepEqual(
    after.rows.map((r) => r.status),
    ["504", "504", "504", "409"],
  );
  assert.equal(
    approved.filter((r) => r.confidence === 100).length,
    approved.length,
  );
  assert.equal(correct(rows, "control"), rows.length);
  assert.equal(rain.cases.length, 8);
  assert.deepEqual(rain.cases[6].accepted, ["SAFE"]);
  assert.equal(rain.participants.length, 6);
  assert.equal(rain.participants.filter((r) => r.issue).length, 1);
  assert.equal(
    rain.participants.filter((r) => !r.issue && r.answers[6] === "SAFE").length,
    4,
  );
});

test("README, release guide and film agree with measured results", () =>
  review(documents));

test("Reject stale counts, swapped balances, missing links and conflicting release names", () => {
  review(documents);
  for (const [key, from, to] of [
    ["overview", "500 of", "501 of"],
    ["notes", "10,001 prices", "10,010 prices"],
    ["overview", "18 of the", "8 of the"],
    ["notes", "$666.67", "$0.01"],
    ["notes", "three retries", "four retries"],
    ["transcript", "73 right", "72 right"],
    ["transcript", "$900.00", "$0.01"],
    ["overview", "#portfolio", "#portfolio-old"],
    ["overview", tag, "v15.8"],
    ["overview", candidate.tag, "v16.1.0"],
    ["notes", tag, tag + "-rc.1"],
  ]) {
    const changed = documents[key].replace(from, to);
    assert.notEqual(changed, documents[key]);
    assert.throws(
      () => review({ ...documents, [key]: changed }),
      assert.AssertionError,
      from,
    );
  }
});

test("Open the README destinations from a fresh document and inspect visible evidence", async () => {
  const browser = await chromium.launch();
  const file = pathToFileURL(
    resolve(__dirname, "../demo/interactive/index.html"),
  ).href;
  const errors = [];
  try {
    for (const id of routes) {
      const page = await browser.newPage({
        offline: true,
        reducedMotion: "reduce",
      });
      page.on("pageerror", (error) => errors.push(error.message));
      await page.goto(file + "#" + id);
      const main = page.locator('main[data-exercise="' + id + '"]');
      await expect(main).toBeVisible();
      if (id === "case-review") {
        await expect(main).toContainText(price);
        await expect(main.locator(".rv-end")).toContainText(candidate.tag);
      }
      if (id === "one-minute") {
        await main.getByRole("button", { name: "3 · Repair" }).click();
        await expect(main.locator(".sx-reel")).toContainText(
          display(sweep.observations) + " amounts per build",
        );
        await expect(main.locator(".sx-reel")).toContainText(
          String(sweep.candidate),
        );
      }
      if (id === "portfolio") {
        const stories = main.locator(".pf-findings article p");
        await expect(stories).toHaveCount(3);
        figures(await stories.nth(0).innerText(), [
          display(sweep.observations),
          "$0",
          "$100",
          sweep.candidate,
          sweep.repair,
        ]);
        figures(await stories.nth(1).innerText(), [
          intended,
          oldBalance,
          newBalance,
          after.settled,
        ]);
        figures(await stories.nth(2).innerText(), [
          rows.length,
          shared.length,
          "3.5",
          27,
          approved.length,
          shared.filter((r) => r.control === "HOLD").length,
        ]);
      }
      if (id === "payment-focus") {
        await expect(main.locator(".pfocus-value")).toHaveText([
          oldBalance,
          newBalance,
          after.settled,
        ]);
        await expect(main.locator(".pfocus-count")).toHaveText([
          "4 debits",
          "3 debits",
          "1 debit",
        ]);
        await expect(main.locator(".pfocus-status b")).toHaveText([
          "200",
          "409",
          "200",
        ]);
      }
      if (id === "ai-evaluation") {
        await expect(main.locator("tbody tr")).toHaveCount(
          rain.participants.length,
        );
        for (const p of rain.participants) {
          const row = main.getByRole("row").filter({ hasText: p.name });
          await expect(row.locator("td strong")).toHaveText(
            p.issue ? "Invalid" : p.answers[6],
          );
          await expect(row.locator("td").last()).toContainText(
            p.score + "/" + rain.cases.length,
          );
        }
      }
      await page.close();
    }
    assert.deepEqual(errors, []);
  } finally {
    await browser.close();
  }
});

// Exercise Next's production rendering and navigation separately from the
// portable HTML. Keep these six journeys outside the JUnit case inventory.
const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { chromium, firefox, webkit, expect } = require("@playwright/test");
const release = require("../evaluation/publication/release.json");
const { ci } = require("../evaluation/publication/main-summary.json").runs;
const policy = require("../evaluation/policy-comparison.json");
const version = require("../app/release.json");
const portfolio = require("../evaluation/launch/portfolio.json");
const { proposals } = require("../evaluation/self-review15.json");
const { rain } = require("../app/ai-evaluation/evidence.json");

const origin = "http://127.0.0.1:" + (process.env.RI_WEB_PORT || 3000);
const repo = "https://github.com/" + policy.repository;
const button = (area, name) => area.getByRole("button", { name, exact: true });
const link = (area, name) => area.getByRole("link", { name });

async function fit(page) {
  await page.evaluate(() => document.fonts.ready);
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - innerWidth,
  );
  expect(overflow, page.url()).toBeLessThanOrEqual(0);
}

async function publication(page, main) {
  for (const [name, target] of [
    ["Failure", "/actions/runs/" + release.firstRun],
    ["Repair", "/commit/" + release.fixCommit],
    [
      "Rerun",
      "/actions/runs/" +
        release.runs.proposal.id +
        "/attempts/" +
        release.runs.proposal.attempt,
    ],
    ["Release", "/releases/tag/" + release.tag],
  ]) {
    await main
      .getByRole("button", { name: new RegExp(name + "$") })
      .first()
      .press("Enter");
    await expect(main.locator(".pub-scene a")).toHaveAttribute(
      "href",
      repo + target,
    );
    await fit(page);
  }
  await expect(main.locator(".pub-trials")).toContainText("0 of 6");
  await button(main, "Fixed timing").press("Enter");
  await expect(main.locator(".pub-trials")).toContainText("6 of 6");
  const queue = main.locator("summary").filter({ hasText: "Queue replay" });
  await queue.press("Enter");
  await expect(queue).toContainText("18 of 18");
  await expect(main.getByText(/Older response arrived last/)).toBeVisible();
  await expect(main.locator(".pub-verdict span")).toHaveText([
    policy.baseline,
    version.tag,
  ]);
  for (const row of policy.proposals) {
    await main
      .getByLabel("Compare a proposal")
      .selectOption(String(row.number));
    await expect(main.locator(".pub-verdict strong")).toHaveText([
      row.before.decision,
      row.after.decision,
    ]);
  }
  const [pdf] = await Promise.all([
    page.waitForEvent("download"),
    link(main, "Case study PDF").click(),
  ]);
  assert(
    readFileSync(await pdf.path()).equals(
      readFileSync("app/publication/Release-review.pdf"),
    ),
    "Native PDF differs from reviewed source",
  );
  await fit(page);
}

async function proof(page, main) {
  for (const [i, key] of ["pytest", "java", "playwright"].entries()) {
    await main.locator(".pc-matrix button").nth(i).press("Enter");
    await expect(main.locator(".pc-hash")).toContainText(
      ci.suites[key].inventory_sha256,
    );
  }
  await button(main, "Public pull requests").press("Enter");
  for (const [i, entry] of portfolio.public.entries()) {
    await main.getByLabel("Compare public records").selectOption(String(i));
    await expect(
      main.getByRole("heading", { name: entry.title }),
    ).toBeVisible();
    await expect(link(main, "Inspect the PR")).toHaveAttribute(
      "href",
      "https://github.com/" + entry.repo + "/pull/" + entry.number,
    );
    await fit(page);
  }
  await button(main, "Our own changes").press("Enter");
  for (const [i, entry] of proposals.entries()) {
    await main.getByLabel("Review a captured").selectOption(String(i));
    const row = policy.proposals.find((p) => p.head === entry.head);
    const cards = main.locator(".pc-policies article");
    await expect(cards.locator("h3")).toHaveText([
      policy.baseline + " · Recorded policy",
      version.tag + " · Policy replay",
    ]);
    await expect(cards.locator("strong")).toContainText([
      row.before.decision,
      row.after.decision,
    ]);
    if (entry.number === 6) {
      await expect(cards.last()).toContainText(
        "package-lock.json and package.json",
      );
      await expect(cards.last()).toContainText(
        "hosted startup and restart check",
      );
    }
    await main.locator("summary").press("Enter");
    await expect(main.locator("li code")).toHaveText(entry.changed);
    await expect(link(main, "Inspect recorded run")).toHaveAttribute(
      "href",
      repo + "/actions/runs/" + entry.run_id + "/attempts/" + entry.attempt,
    );
    await fit(page);
  }
}

async function evaluation(page, main) {
  const press = (name) => button(main, name).press("Enter");
  const edits = main
    .getByRole("group", { name: "Choose an edit" })
    .getByRole("button");
  await expect(edits).toHaveCount(rain.cases.length);
  for (const [i, edit] of rain.cases.entries()) {
    await edits.nth(i).press("Enter");
    await expect(main.getByRole("heading", { name: edit.edit })).toBeVisible();
    await expect(main.getByRole("option")).toHaveCount(
      Object.keys(rain.probes).length,
    );
    await expect(main.locator("tbody tr")).toHaveCount(
      rain.participants.length,
    );
  }
  await press("Confidence");
  await main.getByLabel("Billing rule").selectOption("Parking");
  await expect(main.getByRole("status")).toContainText("2 gains, 0 losses");
  await press("Failure types");
  const categories = main.locator("summary");
  await expect(categories).toHaveCount(4);
  for (const category of await categories.all()) await category.press("Enter");
  await expect(main.getByText(/R29911/)).toBeVisible();
  await fit(page);
  await press("Blind challenge");
  await press("Generate a receipt");
  const sample = main.getByRole("article");
  const [units, amount] = (await sample.locator("#blind-receipt").innerText())
    .match(/\d+/g)
    .map(Number);
  const expected = 900 + 17 * (units - 100);
  await press(expected === amount ? "PASS" : "HOLD");
  await expect(sample.getByRole("status")).toContainText("Correct");
  await expect(sample.getByRole("status")).toContainText(expected + "¢");
  await press("Try another");
  await expect(sample.getByRole("status")).toBeEmpty();
  await fit(page);
}

async function journey(engine, browser, width) {
  const page = await browser.newPage({
    baseURL: origin,
    viewport: { width, height: 844 },
    reducedMotion: "reduce",
    serviceWorkers: "block",
  });
  page.setDefaultTimeout(10000);
  const errors = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (msg) => {
    if (msg.type() === "error") errors.push(msg.text());
  });
  page.on("response", (response) => {
    if (response.status() >= 400) errors.push(response.status());
  });
  await page.route(/^https?:/, (route) => {
    if (new URL(route.request().url()).origin === origin)
      return route.continue();
    errors.push("Off-origin request");
    return route.abort();
  });
  try {
    const main = page.getByRole("main");
    const follow = async (name, path, exercise) => {
      await link(main, name).press("Enter");
      await page.waitForURL(origin + path);
      await expect(main).toHaveAttribute("data-exercise", exercise);
      await fit(page);
    };
    await page.goto("/portfolio");
    await expect(main).toHaveAttribute("data-exercise", "portfolio");
    await fit(page);
    const [handout] = await Promise.all([
      page.waitForEvent("download"),
      link(main, "Download portfolio PDF").press("Enter"),
    ]);
    assert.equal(
      handout.suggestedFilename(),
      "Erdal-Kilic-Engineering-Portfolio.pdf",
    );
    assert(
      readFileSync(await handout.path()).equals(
        readFileSync("app/portfolio/Portfolio.pdf"),
      ),
      "Portfolio PDF differs from the reviewed handout",
    );
    await page.goto("/publication");
    await expect(main).toHaveAttribute("data-exercise", "release-review");
    await publication(page, main);
    await follow("Engineering evidence", "/proof", "engineering");
    await proof(page, main);
    await follow("Review PR #9", "/publication", "release-review");
    await follow("Engineering evidence", "/proof", "engineering");
    await follow("Compare AI decisions", "/ai-evaluation", "ai-evaluation");
    await evaluation(page, main);
    await follow("Back to cases", "/challenge", "case-review");
    assert.deepEqual(errors, []);
    console.log(
      engine.name(),
      width,
      "· native portfolio PDF, release investigation, evidence and AI review passed",
    );
  } finally {
    await page.close();
  }
}

async function checkNativeReview() {
  for (const engine of [chromium, firefox, webkit]) {
    const browser = await engine.launch(
      engine === firefox && process.env.RI_FIREFOX_HOME
        ? {
            env: {
              ...process.env,
              CFFIXED_USER_HOME: process.env.RI_FIREFOX_HOME,
            },
          }
        : {},
    );
    try {
      for (const width of [1360, 390]) await journey(engine, browser, width);
    } finally {
      await browser.close();
    }
  }
}
module.exports = { checkNativeReview };
if (require.main === module)
  checkNativeReview().catch((error) => {
    console.error(error);
    process.exitCode = 1;
  });

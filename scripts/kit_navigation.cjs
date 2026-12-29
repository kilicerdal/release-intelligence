const { expect } = require("@playwright/test");
const { chromium, firefox, webkit } = require("playwright");
const { resolve, dirname, join } = require("node:path");
const { readFileSync } = require("node:fs");
const { pathToFileURL } = require("node:url");
const policy = require("../evaluation/policy-comparison.json");
const version = require("../app/release.json");
// This path is the checked, freshly extracted Start.html, never a remote URL.
const file = pathToFileURL(resolve(process.argv[2])).href;
async function run(engine, width) {
  const home = process.env.RI_FIREFOX_HOME;
  const browser = await engine.launch(
    engine === firefox && home
      ? { env: { ...process.env, CFFIXED_USER_HOME: home } }
      : {},
  );
  const requests = [],
    errors = [];
  const tick = Date.now();

  try {
    const page = await browser.newPage({
      viewport: { width, height: 870 },
      reducedMotion: "reduce",
    });
    page.on("pageerror", (err) => errors.push(String(err)));
    page.on("request", (req) => {
      if (/^https?:/.test(req.url())) requests.push(req.url());
    });
    await page.route(/^https?:/, (r) => r.abort());
    await page.goto(file);
    await expect(page.locator(".px-source")).toContainText(version.tag);
    const fit = async () =>
      expect(
        await page.evaluate(
          () => document.documentElement.scrollWidth - innerWidth,
        ),
      ).toBeLessThanOrEqual(0);
    const open = async (name) => {
      const scope =
        name === "All cases"
          ? page.getByRole("navigation", { name: "Offline exercises" })
          : page.getByRole("main");
      await scope.getByRole("link", { name, exact: true }).press("Enter");
      if (name === "All cases") await show("home");
    };
    const show = async (id) => {
      await expect(
        page.locator('main[data-exercise="' + id + '"]'),
      ).toBeVisible();
      await fit();
    };
    await show("home");
    await page.locator('main a[href="#portfolio"]').first().press("Enter");
    await show("portfolio");
    const [handout] = await Promise.all([
      page.waitForEvent("download"),
      open("Download portfolio PDF"),
    ]);
    expect(handout.suggestedFilename()).toBe(
      "Erdal-Kilic-Engineering-Portfolio.pdf",
    );
    expect(
      readFileSync(await handout.path()).equals(
        readFileSync(join(dirname(resolve(process.argv[2])), "Portfolio.pdf")),
      ),
    ).toBe(true);
    await page
      .getByRole("main")
      .getByRole("link", { name: "All cases", exact: true })
      .press("Enter");
    await show("home");
    await page.locator('main a[href="#release-review"]').first().press("Enter");
    await show("release-review");
    await expect(page.getByLabel("Compare a proposal")).toHaveValue("6");
    await expect(page.locator(".pub-verdict span")).toHaveText([
      policy.baseline,
      version.tag,
    ]);
    await expect(page.locator(".pub-verdict strong")).toHaveText([
      "REVIEW",
      "BLOCK",
    ]);
    const reason = await page.locator(".pub-verdict + p").innerText();
    expect(reason).toContain("hosted startup and restart check");
    const [brief] = await Promise.all([
      page.waitForEvent("download"),
      page.getByRole("link", { name: "Case study PDF", exact: true }).click(),
    ]);
    expect(
      readFileSync(await brief.path()).equals(
        readFileSync(
          join(dirname(resolve(process.argv[2])), "Release-review.pdf"),
        ),
      ),
    ).toBe(true);
    await page.reload();
    await show("release-review");
    await page.locator('main a[href="#home"]').first().press("Enter");
    await show("home");
    await open("Explore the engineering evidence");
    await show("engineering");
    await page.getByRole("button", { name: "Our own changes" }).press("Enter");
    const index =
      require("../evaluation/self-review15.json").proposals.findIndex(
        (p) => p.number === 6,
      );
    await page.getByLabel("Review a captured").selectOption(String(index));
    const verdicts = page.locator(".pc-policies article");
    await expect(verdicts.first()).toContainText(
      policy.baseline + " · Recorded policy",
    );
    await expect(verdicts.last()).toContainText(
      version.tag + " · Policy replay",
    );
    await expect(verdicts.locator("strong")).toContainText(["REVIEW", "BLOCK"]);
    await expect(verdicts.last().locator("p")).toHaveText(reason);
    await fit();
    await page.locator('main a[href="#home"]').press("Enter");
    await show("home");
    await page
      .getByRole("link", { name: /Take the five-minute challenge/ })
      .press("Enter");
    await show("case-review");
    const press = (name) =>
      page.getByRole("button", { name, exact: true }).press("Space");
    const records = ["build", "assertion", "refund", "bill", "decision"];
    const inspect = async (record) => {
      const id = "evidence-" + record;
      await page.locator('main a[href="#' + id + '"]').press("Enter");
      await show(id);
      await open("Back to my review");
      await show("case-review");
    };
    for (const [i, choice] of [1, 0, 2, 1, 1].entries()) {
      if (i === 2)
        for (let step = 1; step < 4; step++) await press("Advance transaction");
      await page.locator("main .rv-option").nth(choice).press("Enter");
      await inspect(records[i]);
      await press(i === 4 ? "View my report" : "Next chapter");
    }
    await expect(
      page.getByRole("heading", { name: "5 of 5 decisions supported" }),
    ).toBeFocused();
    await fit();
    for (const record of records) await inspect(record);
    await expect(
      page.getByRole("heading", { name: "5 of 5 decisions supported" }),
    ).toBeVisible();
    for (const [view, label] of [
      ["proof-lab", "Remove evidence"],
      ["parcel", "Parcel pricing"],
      ["race", "Race the refunds"],
      ["model-test", "Fix an AI test"],
      ["second-opinion", "Second opinion"],
      ["model-study", "Confidence study"],
    ]) {
      const mobile = page.locator("main .rv-mobile summary");
      if (await mobile.isVisible()) await mobile.press("Enter");
      await page
        .getByRole("navigation", { name: "Workshop" })
        .getByRole("link", { name: label, exact: true })
        .press("Enter");
      await show(view);
    }
    await open("Back to cases");
    await show("home");
    for (const [which, name] of [
      ["java", "Review the Java change"],
      ["rebate", "Review a rebate change"],
    ]) {
      await open(name);
      await show(which);
      await expect(page.locator("[data-result]")).toHaveCount(0);
      await page
        .getByRole("button", { name: "Hold for a test" })
        .press("Space");
      await expect(page.locator("[data-result=held]")).toBeFocused();
      await open("Trace all five builds");
      for (const id of [
        "baseline",
        "candidate",
        "control",
        "regression",
        "repair",
      ]) {
        await show(which + "-" + id);
        if (id !== "repair")
          await page.getByRole("link", { name: /Next ·/ }).press("Enter");
      }
      await page.reload();
      await show(which + "-repair");
      await open("All cases");
      await show("home");
    }
    await page
      .getByRole("link", { name: /Test effectiveness explorer/ })
      .press("Enter");
    await show("effectiveness");
    await expect(page.getByRole("status")).toContainText("0 of 2 detected");
    await page.getByRole("button", { name: "Select all", exact: true }).click();
    await expect(page.getByRole("status")).toContainText("2 of 2 detected");
    await page
      .getByRole("link", { name: /Inspect the failing build/ })
      .first()
      .press("Enter");
    await show("java-regression");
    await page.goBack();
    await show("effectiveness");
    await expect(page.getByRole("status")).toContainText("2 of 2 detected");
    await open("All cases");
    await open("AI vs. rules");
    await show("ai-challenge");
    for (const [i, id] of ["C45659", "C38811", "C82570"].entries()) {
      await expect(page.locator("[data-answer]")).toHaveCount(0);
      await page
        .getByRole("button", { name: "Hold", exact: true })
        .press("Space");
      await expect(page.locator("[data-answer]")).toHaveAttribute(
        "data-answer",
        id,
      );
      await fit();
      await expect(page.locator("[data-answer]")).toBeFocused();
      if (i < 2) {
        await page.getByRole("button", { name: "Next charge" }).press("Enter");
        await expect(
          page.getByRole("main").getByRole("heading", { level: 1 }),
        ).toBeFocused();
      }
    }
    await open("All cases");
    await open("Compare repairs");
    await show("compare");
    const buttons = page
      .getByRole("group", { name: "Refund scenario" })
      .getByRole("button");
    const cards = page.locator(".px-policy");
    await expect(cards).toHaveCount(3);
    await expect(cards.nth(1)).toContainText("$40.00 missing");
    await expect(cards.last()).toContainText("3 of 3 controls");
    await fit();
    await buttons.nth(2).press("Enter");
    await expect(cards.first()).toContainText("$0.01 over limit");
    await expect(page.locator(".px-limit")).toContainText("$60.00 total");
    await fit();
    await open("All cases");
    await open("AI audit");
    await show("counsel");
    const bill = page.locator("[data-exercise=counsel]");
    await expect(bill).toContainText("C72873");
    for (let i = 1; i <= 3; i++) {
      await expect(bill.locator("li")).toHaveCount(i);
      await fit();
      if (i !== 3) await bill.getByText("Next calculation step").press("Space");
    }
    await expect(bill).toContainText("PASS → REVIEW");
    await expect(bill).toContainText("$0.04");
    await expect(bill.locator(".px-answer")).toContainText("$18.35");
    await page.getByRole("button", { name: "Dark mode" }).click();
    await expect(bill).toContainText("PASS → REVIEW");
    await bill.getByText("Replay calculation").click();
    await expect(bill.locator("li")).toHaveCount(1);
    await fit();
    expect(errors).toEqual([]);
    expect(requests).toEqual([]);
    return {
      browser: engine.name(),
      width,
      ms: Date.now() - tick,
      requests,
      errors,
    };
  } finally {
    await browser.close();
  }
}
(async () => {
  const runs = [];
  for (const engine of [chromium, firefox, webkit])
    for (const w of [320, 1360]) runs.push(await run(engine, w));
  console.log(
    "Extracted launch package ·",
    runs.length,
    "offline browser and viewport combinations passed · no requests or browser errors",
  );
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});

// Keyboard navigation, recorded evidence, phone layout and accessibility of launch routes.
const { chromium, firefox, webkit, expect } = require("@playwright/test");
const { pathToFileURL } = require("node:url");
const { resolve } = require("node:path");
const { readFileSync } = require("node:fs");
const url = pathToFileURL(resolve("demo/interactive/index.html")).href;
const axe = readFileSync(require.resolve("axe-core/axe.min.js"), "utf8");
async function inspect(engine) {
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
  const issues = [];
  try {
    const page = await browser.newPage({ reducedMotion: "reduce" });
    page.on("pageerror", (err) => issues.push(err.message));
    await page.route(/^https?:/, (r) => {
      issues.push("Unrequested external navigation");
      return r.abort();
    });
    const open = async (id) => {
      await page.goto(url + "#" + id);
      await expect(
        page.locator('main[data-exercise="' + id + '"]'),
      ).toBeVisible();
    };
    const press = async (name) =>
      page.getByRole("button", { name, exact: true }).press("Enter");
    const check = async () => {
      await page.evaluate(() => document.fonts.ready);
      const dimensions = await page.evaluate(
        () => document.documentElement.scrollWidth - innerWidth,
      );
      expect(dimensions, page.url()).toBeLessThanOrEqual(0);
      if (engine === chromium) {
        const violations = await page.evaluate(async () =>
          (await window.axe.run()).violations.map((v) => [
            v.id,
            v.nodes[0].target,
            v.nodes[0].failureSummary,
          ]),
        );
        expect(violations, page.url()).toEqual([]);
      }
    };
    await open("home");
    if (engine === chromium) await page.addScriptTag({ content: axe });
    for (const id of [
      "one-minute",
      "engineering",
      "ai-evaluation",
      "regression-story",
      "portfolio",
      "payment-focus",
    ]) {
      await expect(
        page.locator('main a[href="#' + id + '"]').first(),
      ).toBeVisible();
    }
    for (const width of [320, 390, 1360]) {
      await page.setViewportSize({ width, height: 844 });
      for (const theme of ["light", "dark"]) {
        if ((await page.locator("html").getAttribute("data-theme")) !== theme)
          await page.locator(".st-static button").click();
        await open("case-review");
        await page.evaluate(() => document.fonts.ready);
        await expect(page.locator("main")).toContainText("Erdal Kilic");
        await expect(
          page
            .locator(
              'main a[href="https://github.com/kilicerdal/release-intelligence"]',
            )
            .first(),
        ).toBeAttached();
        if (width === 390) {
          const last = await page.locator(".rv-option").last().boundingBox();
          expect(last.y + last.height).toBeLessThanOrEqual(844);
        }
        await open("home");
        await check();
        const portfolio = page.getByRole("link", {
          name: "Engineering portfolio",
          exact: true,
        });
        await expect(portfolio).toBeInViewport({ ratio: 1 });
        await portfolio.press("Enter");
        await expect(
          page.locator('main[data-exercise="portfolio"]'),
        ).toBeFocused();
        const outcome = page.locator(".pf-outcome");
        await expect(outcome).toContainText("BLOCK");
        await check();
        await press("Add assertion");
        await expect(outcome).toContainText("BLOCK");
        await press("Repair code");
        await expect(outcome).toContainText("MAPPED CHECKS PASSED");
        await check();
        await page
          .locator('main a[href="#payment-focus"]')
          .first()
          .press("Enter");
        await expect(
          page.locator('main[data-exercise="payment-focus"]'),
        ).toBeFocused();
        await check();
        await open("one-minute");
        await check();
        for (let i = 0; i < 3; i++) await press("Next scene");
        await expect(page.locator("main")).toContainText("Review the repair");
        await press("Start over");
        await open("engineering");
        await check();
        await press("Public pull requests");
        const select = page.locator("main select").first();
        for (const id of ["0", "1", "2"]) {
          await select.selectOption(id);
          await expect(page.locator("main .pc-signal")).toContainText(
            "Insufficient evidence",
          );
          await check();
        }
        await press("Our own changes");
        for (const id of ["0", "1", "2", "3", "4", "5", "6", "7"]) {
          await select.selectOption(id);
          await expect(page.locator("main .pc-signal")).toContainText(
            id === "0" || id === "2" ? "BLOCK" : "REVIEW",
          );
        }
        await check();
        await page
          .locator("main .pc-jump a[href='#regression-story']")
          .press("Enter");
        await expect(
          page.locator('main[data-exercise="regression-story"]'),
        ).toBeFocused();
        await check();
        await expect(page.locator(".pc-risk")).toHaveCount(1);
        await page.locator("main select").first().selectOption("intake");
        await press("Next stage");
        await press("Next stage");
        await expect(
          page.getByRole("heading", { name: "Action confirmed" }),
        ).toHaveCount(2);
        await check();
        await press("Restart replay");
      }
    }
    expect(issues).toEqual([]);
    console.log(
      engine.name(),
      "· 3 widths × 2 themes · launch paths, controls and decision checks passed",
    );
  } finally {
    await browser.close();
  }
}
(async () => {
  for (const b of [chromium, firefox, webkit]) await inspect(b);
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});

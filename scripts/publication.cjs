// Verify the actual offline bundle. Never navigate to the external records.
const { chromium, firefox, webkit, expect } = require("@playwright/test");
const { pathToFileURL } = require("node:url");
const { readFileSync } = require("node:fs");
const { resolve } = require("node:path");
const assert = require("node:assert/strict");
const { proposals } = require("../evaluation/policy-comparison.json");
const release = require("../evaluation/publication/release.json");
const file = pathToFileURL(resolve("demo/interactive/index.html")).href;
const pdf = readFileSync("app/publication/Release-review.pdf");
const axe = readFileSync(require.resolve("axe-core/axe.min.js"), "utf8");

async function audit(page) {
  const errors = await page.evaluate(async () =>
    (await window.axe.run()).violations.map((v) => [
      v.id,
      v.nodes[0].target,
      v.nodes[0].failureSummary,
    ]),
  );
  assert.deepEqual(errors, []);
}

async function check(engine) {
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
    const page = await browser.newPage({
      reducedMotion: "reduce",
      offline: true,
    });
    const errors = [];
    page.on("pageerror", (e) => errors.push(e.message));
    await page.route(/^https?:/, (r) => {
      errors.push("Unexpected outbound request");
      return r.abort();
    });
    await page.goto(file + "#home");
    await page.getByRole("link", { name: "Review PR #9" }).press("Enter");
    const main = page.locator('main[data-exercise="release-review"]');
    await expect(main).toBeFocused();
    const button = (name) => main.getByRole("button", { name, exact: true });
    const expectWidth = async () => {
      await page.evaluate(() => document.fonts.ready);
      assert(
        await page.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth,
        ),
        "Horizontal overflow",
      );
    };
    if (engine === chromium) await page.addScriptTag({ content: axe });
    for (const width of [1360, 390, 320]) {
      await page.setViewportSize({ width, height: 844 });
      for (const theme of ["light", "dark"]) {
        if ((await page.locator("html").getAttribute("data-theme")) !== theme)
          await page.locator(".st-static button").click();
        await expect(main).toContainText("The warning never appeared");
        await expect(main).toContainText("e2e/intake.spec.ts:91");
        await expectWidth();
        if (engine === chromium) {
          if (process.env.RI_CAPTURE_PUBLICATION === "1")
            await page.screenshot({
              path: ".local/review154/" + width + "-" + theme + ".png",
              fullPage: true,
            });
          await audit(page);
        }
        for (const [next, text] of [
          ["Repair", "24 of 24"],
          ["Rerun", release.mergeTree.slice(0, 8)],
          ["Release", release.downloads + " files"],
        ]) {
          await button("Next · " + next).press("Enter");
          await expect(main.locator(".pub-scene")).toContainText(text);
          await expectWidth();
        }
        await button("Start again").press("Enter");
        await expect(main.locator(".pub-trials")).toContainText("0 of 6");
        await button("Fixed timing").press("Enter");
        await expect(main.locator(".pub-trials")).toContainText("6 of 6");
        const queue = main
          .locator("summary")
          .filter({ hasText: "Queue replay" });
        await queue.press("Enter");
        await expect(
          main.getByText(/Older response arrived last/),
        ).toBeVisible();
        await expect(queue).toContainText("18 of 18");
        const picker = main.getByLabel("Compare a proposal");
        const paths = main
          .locator("summary")
          .filter({ hasText: "Files in PR" });
        await paths.press("Enter");
        for (const p of proposals) {
          await picker.selectOption(String(p.number));
          await expect(main.locator(".pub-verdict strong")).toHaveText([
            p.before.decision,
            p.after.decision,
          ]);
          await expect(main.locator("li code")).toHaveText(p.changed);
          await expect(
            main.getByRole("link", { name: /View the original run/ }),
          ).toHaveAttribute("href", new RegExp("/" + p.runId + "$"));
          await expectWidth();
        }
        await picker.selectOption("6");
        await expect(main.locator(".pub-verdict strong")).toHaveText([
          "REVIEW",
          "BLOCK",
        ]);
        const prints = main
          .locator("summary")
          .filter({ hasText: "Commit and published" });
        await prints.press("Enter");
        await expect(
          main.getByText(release.html, { exact: true }),
        ).toBeVisible();
        await expectWidth();
        if (engine === chromium) await audit(page);
        await prints.press("Enter");
        await paths.press("Enter");
        await queue.press("Enter");
        await button("Original timing").press("Enter");
      }
    }
    const [download] = await Promise.all([
      page.waitForEvent("download"),
      main.getByRole("link", { name: "Case study PDF" }).click(),
    ]);
    assert.equal(download.suggestedFilename(), "Release-Intelligence-PR-9.pdf");
    assert(readFileSync(await download.path()).equals(pdf));
    await page.reload();
    await expect(main.locator(".pub-steps button").first()).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    await main.getByRole("link", { name: "All cases" }).press("Enter");
    await expect(page.locator('main[data-exercise="home"]')).toBeFocused();
    assert.deepEqual(errors, []);
    console.log(
      engine.name() +
        " · four stages, both timings, eight comparisons, PDF, 3 widths × 2 themes passed",
    );
  } finally {
    await browser.close();
  }
}

(async () => {
  for (const engine of [chromium, firefox, webkit]) await check(engine);
})().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});

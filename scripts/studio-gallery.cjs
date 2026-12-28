// Run against a seeded local production build. All screenshots use synthetic data.
const { chromium } = require("playwright");
const { mkdirSync } = require("node:fs");
const out = process.env.RI_GALLERY || "showcase";
mkdirSync(out, { recursive: true });
(async () => {
  const browser = await chromium.launch();
  try {
    const page = await browser.newPage({
      baseURL: "http://127.0.0.1:" + (process.env.RI_WEB_PORT || 3000),
      viewport: { width: 1360, height: 940 },
      reducedMotion: "reduce",
    });
    page.setDefaultTimeout(8000);
    const errors = [];
    page.on("pageerror", (e) => errors.push(e.message));
    async function capture(name) {
      await page.evaluate(() => document.fonts.ready);
      await page.screenshot({
        path: out + "/" + name + "-v4.2.png",
        animations: "disabled",
        fullPage: true,
      });
    }
    await page.goto("/studio");
    await page.locator(".st-case").waitFor();
    await capture("interactive-tour");
    await page.getByRole("button", { name: "Investigate first" }).click();
    await page.getByRole("button", { name: "Trace the impact" }).click();
    await page.locator(".st-map button").nth(1).click();
    await capture("impact");
    await page.getByRole("button", { name: "Simulate the retry" }).click();
    await page.getByRole("button", { name: "Request 2" }).click();
    await page.locator(".st-result.bad").waitFor();
    await capture("simulator");
    await page.setViewportSize({ width: 390, height: 844 });
    await capture("mobile-replay");
    await page.setViewportSize({ width: 1360, height: 940 });
    await page.getByRole("button", { name: "View report" }).click();
    const download = page.waitForEvent("download");
    await page.getByRole("button", { name: "Download PDF" }).click();
    await (await download).saveAs(out + "/Northstar-release-brief.pdf");
    await page.evaluate(() => localStorage.setItem("ri:theme", "dark"));
    await page.goto("/studio#architecture");
    await page.reload();
    await page.locator(".st-map button").nth(2).click();
    await capture("architecture");
    await page.goto("/arena#compare/v4/14");
    await page.locator(".arena-picks").first().waitFor();
    await capture("arena");
    await page.evaluate(() => localStorage.setItem("ri:theme", "light"));
    await page.goto("/engineering#performance");
    await page.locator(".eng-delay").waitFor();
    await capture("engineering");
    if (errors.length) throw new Error(errors.join(", "));
  } finally {
    await browser.close();
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});

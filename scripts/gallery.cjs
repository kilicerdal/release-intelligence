// Generate the published gallery and phone comparison from a running local build.
const { chromium } = require("playwright");
const { mkdirSync } = require("node:fs");
const assert = require("node:assert/strict");
const baseURL = `http://127.0.0.1:${process.env.RI_WEB_PORT || 3000}`;
const output = process.env.RI_GALLERY || "showcase";
const shots = [
  ["lab", ".rl-cover", "evidence-lab-v4.1"],
  ["", ".banner", "assessment-v4.1"],
  ["lab#study", ".rl-bars", "study-v4.1"],
  ["reviews", ".stackLab", "reviews-v4.1"],
];
(async () => {
  const browser = await chromium.launch();
  try {
    for (const width of [1360, 390, 768, 320]) {
      const page = await browser.newPage({
        baseURL,
        viewport: { width, height: width === 390 ? 844 : 900 },
        reducedMotion: "reduce",
      });
      const errors = [];
      page.on("pageerror", (e) => errors.push(e.message));
      await page.route("**/*", (r) =>
        new URL(r.request().url()).origin === baseURL
          ? r.continue()
          : r.abort(),
      );
      page.setDefaultTimeout(6500);
      for (const [path, target, name] of shots) {
        await page.goto("/" + path);
        await page.locator(target).first().waitFor();
        await page.evaluate(() => document.fonts.ready);
        if (path === "reviews")
          await page.locator(".queueBox a").first().waitFor();
        if (path === "")
          await page.getByText("Needs review", { exact: true }).waitFor();
        const overflow = await page.evaluate(
          () => document.documentElement.scrollWidth - innerWidth,
        );
        assert.equal(overflow, 0, `${path} at ${width}`);
        if (width === 1360 || width === 390) {
          const dir = width === 1360 ? output : ".local/gallery-mobile";
          mkdirSync(dir, { recursive: true });
          await page.screenshot({
            path: dir + "/" + name + ".png",
            animations: "disabled",
          });
        }
      }
      assert.deepEqual(errors, []);
      console.log(width, "passed");
      await page.close();
    }
  } finally {
    await browser.close();
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});

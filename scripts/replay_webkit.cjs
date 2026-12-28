// Execute only against the short-lived loopback server started by replay_webkit.py.
const { chromium, firefox, webkit, expect } = require("@playwright/test");
const assert = require("node:assert/strict");

async function exercise(browser, route, origin) {
  const page = await browser.newPage();
  const errors = [];
  page.on("pageerror", (error) => errors.push(error.message));
  let release;
  const blocked = new Promise((resolve) => {
    release = resolve;
  });
  const search = route === "reviews";
  const control = search
    ? page.getByRole("searchbox", { name: "Search reviews" })
    : page.getByRole("button", { name: "Continue to mapping" });
  let pending = 0;
  await page.route(/\.js(\?|$)/, async (request) => {
    if (request.request().resourceType() === "script") {
      pending++;
      await blocked;
    }
    await request.continue();
  });
  try {
    await page.goto(origin + "/" + route, { waitUntil: "commit" });
    await expect(control).toBeVisible();
    await expect.poll(() => pending).toBeGreaterThan(0);
    const early = await control.isEnabled();
    // Send the same first user action if the browser actually permits it.
    if (early) {
      if (search) await control.fill("parcel");
      else await control.click();
    }
    release();
    await page.waitForLoadState("load");
    await expect(control).toBeEnabled();
    if (search) {
      await expect(
        page.locator(".queueBox").getByRole("link", { name: /Northstar/i }),
      ).toBeVisible();
      await control.fill("parcel");
      await expect(
        page.locator(".queueBox").getByRole("link", { name: /parcel/i }),
      ).toHaveAttribute("href", /[?&]q=parcel&run=\d+#selected$/);
    } else {
      await control.click();
      await expect(
        page.getByRole("button", { name: "Check evidence" }),
      ).toBeVisible();
    }
    assert.deepEqual(errors, []);
    return { enabledBeforeScripts: early, afterScripts: "passed" };
  } finally {
    release();
    await page.close();
  }
}
async function run() {
  const origin = "http://127.0.0.1:" + Number(process.env.RI_WEB_PORT);
  const samples = [];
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
      for (const page of ["reviews", "intake"]) {
        samples.push({
          engine: engine.name(),
          page,
          ...(await exercise(browser, page, origin)),
        });
      }
    } finally {
      await browser.close();
    }
  }
  console.log(JSON.stringify(samples));
}
run().catch((err) => {
  console.error(err);
  process.exitCode = 1;
});

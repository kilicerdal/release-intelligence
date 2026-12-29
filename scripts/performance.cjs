// Lab limits for the self-contained demo. No remote dependencies, cold network or API timing.
const { createHash } = require("node:crypto");
const assert = require("node:assert/strict");
const { readFileSync, mkdirSync, writeFileSync } = require("node:fs");
const { pathToFileURL } = require("node:url");
const { resolve } = require("node:path");
const { gzipSync } = require("node:zlib");
const { chromium } = require("playwright");
const { expect } = require("@playwright/test");

const limits = {
  bytes: 1_200_000,
  gzipBytes: 430_000,
  readyP75Ms: 2000,
  interactionP95Ms: 250,
  retainedHeapBytes: 32 * 1024 * 1024,
  heapGrowthBytes: 6 * 1024 * 1024,
};

function verify(measured) {
  for (const [metric, cap] of Object.entries(limits)) {
    const value = measured[metric];
    assert.ok(
      Number.isFinite(value) && value >= 0 && value <= cap,
      metric + " measured " + value + " (limit " + cap + ")",
    );
  }
}
function percentile(samples, fraction) {
  return [...samples].sort((a, b) => a - b)[
    Math.ceil(samples.length * fraction) - 1
  ];
}

async function inspect(page, url) {
  await page.goto(url + "#case-review", { waitUntil: "commit" });
  await expect(page.locator(".rv-option")).toHaveCount(2);
  return page.evaluate(async () => {
    await document.fonts.ready;
    await new Promise((resolve) =>
      requestAnimationFrame(() => requestAnimationFrame(resolve)),
    );
    if (
      [...document.querySelectorAll(".rv-option")].some(
        (b) => b.disabled || !b.getClientRects().length,
      )
    )
      throw Error("First decision unavailable");
    return Math.ceil(performance.now());
  });
}
async function exercise(page, rounds) {
  return page.evaluate(async (rounds) => {
    const timings = [];
    for (let i = 0; i < rounds; i++) {
      const choice = document.querySelectorAll(".pc-group button")[(i + 1) % 3];
      const begin = performance.now();
      choice.click();
      await new Promise((done) =>
        requestAnimationFrame(() => requestAnimationFrame(done)),
      );
      if (
        choice.getAttribute("aria-pressed") !== "true" ||
        !document.querySelector(".pc-sheet h2")
      )
        throw Error("Missing updated view");
      timings.push(Math.ceil(performance.now() - begin));
    }
    return timings;
  }, rounds);
}
async function measure() {
  const filename = resolve("demo/interactive/index.html");
  const data = readFileSync(filename);
  const url = pathToFileURL(filename).href;
  const browser = await chromium.launch();
  try {
    const ready = [],
      errors = [];
    let page;
    for (let i = 0; i < 5; i++) {
      page = await browser.newPage({ viewport: { width: 390, height: 844 } });
      page.on("pageerror", (e) => errors.push(e.message));
      await page.route(/^https?:/, (route) => {
        errors.push(route.request().url());
        return route.abort();
      });
      ready.push(await inspect(page, url));
      if (i < 4) await page.close();
    }
    await page.goto(url + "#engineering");
    await page.locator(".pc-matrix").waitFor();
    const session = await page.context().newCDPSession(page);
    async function heap() {
      await session.send("HeapProfiler.collectGarbage");
      return (await session.send("Runtime.getHeapUsage")).usedSize;
    }
    await exercise(page, 6);
    const before = await heap();
    const interaction = await exercise(page, 36);
    const after = await heap();
    assert.deepEqual(errors, []);
    const measurements = {
      bytes: data.length,
      gzipBytes: gzipSync(data, { level: 9 }).length,
      readyP75Ms: percentile(ready, 0.75),
      interactionP95Ms: percentile(interaction, 0.95),
      retainedHeapBytes: after,
      heapGrowthBytes: Math.max(0, after - before),
    };
    assert.deepEqual(
      readFileSync(filename),
      data,
      "Demo changed during measurement",
    );
    const report = {
      html_sha256: createHash("sha256").update(data).digest("hex"),
      viewport: page.viewportSize(),
      platform: process.platform,
      browser: browser.version(),
      limits,
      measurements,
      ready,
      interaction,
      before,
      after,
    };
    mkdirSync(".local", { recursive: true });
    writeFileSync(
      ".local/portable-performance.json",
      JSON.stringify(report, null, 2) + "\n",
    );
    console.log("Measured in Chromium", measurements);
    verify(measurements);
  } finally {
    await browser.close();
  }
}
if (require.main === module) {
  verify(limits);
  for (const [name, n] of Object.entries(limits)) {
    assert.throws(() => verify({ ...limits, [name]: n + 1 }));
    assert.throws(() => verify({ ...limits, [name]: NaN }));
  }
  assert.equal(percentile([19, 12, 3, 7, 5], 0.75), 12);
  measure().catch((error) => {
    console.error(error);
    process.exitCode = 1;
  });
}

const { chromium } = require("playwright");
const { writeFileSync, mkdirSync } = require("node:fs");
const origin = "http://127.0.0.1:3000";
function summarize(items) {
  const values = [...items].sort((a, b) => a - b);
  return {
    n: values.length,
    median: Math.round((values[9] + values[10]) * 5) / 10,
    p95: Math.round(values[18] * 10) / 10,
    ms: items,
  };
}
(async () => {
  mkdirSync("showcase", { recursive: true });
  const browser = await chromium.launch();
  try {
    const page = await browser.newPage({
      baseURL: origin,
      viewport: { width: 1360, height: 948 },
      reducedMotion: "reduce",
    });
    const metrics = {
      browser: browser.version(),
      sample:
        "Local production server, warm browser, sequential navigation. Milliseconds until the target is visible. Excludes startup.",
    };
    for (const [route, selector, file] of [
      ["/", ".amber", "candidate"],
      ["/workbench", ".proofMatrix", "workbench"],
      ["/workbench#ai-study", ".meterLab", "study"],
      ["/reviews", ".stackLab", "queue"],
    ]) {
      await page.goto(route);
      await page.locator(selector).first().waitFor({ timeout: 8000 });
      await page.evaluate(() => document.fonts.ready);
      if (file !== "queue")
        await page.screenshot({ path: "showcase/" + file + "-v2.png" });
      if (file === "study") continue;
      const values = [];
      for (let i = 0; i < 20; i++) {
        await page.goto(route);
        await page.locator(selector).first().waitFor({ timeout: 8000 });
        values.push(
          Math.round((await page.evaluate(() => performance.now())) * 10) / 10,
        );
      }
      metrics[file] = summarize(values);
    }
    const exported = await page.request.get(
      origin + "/api/comparison?download=true",
    );
    if (!exported.ok()) throw Error("Export failed");
    const content = await exported.json();
    if (
      content.runs.length !== 3 ||
      JSON.stringify(content).includes("reviewer")
    )
      throw Error("Check contents before sharing");
    writeFileSync(
      "showcase/settlement-evidence.json",
      JSON.stringify(content, null, 2) + "\n",
    );
    writeFileSync(
      "evaluation/v2/performance.json",
      JSON.stringify(metrics, null, 2) + "\n",
    );
    console.log(JSON.stringify(metrics));
  } finally {
    await browser.close();
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});

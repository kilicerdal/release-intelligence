import { test, expect } from "@playwright/test";
import { readFile } from "node:fs/promises";
import { createServer } from "node:http";
import { once } from "node:events";

test("a nested Pages path serves the whole tour from one HTML document", async ({
  page,
}) => {
  const html = await readFile("demo/interactive/index.html");
  const mount = "/release-intelligence/";
  const seen: string[] = [],
    errors: string[] = [];
  const server = createServer((req, res) => {
    seen.push(req.method + " " + req.url);
    if (req.method !== "GET" || req.url !== mount) {
      res.writeHead(404).end();
      return;
    }
    res
      .writeHead(200, {
        "content-type": "text/html; charset=utf-8",
        "cache-control": "no-store",
      })
      .end(html);
  });
  server.listen(0, "127.0.0.1");
  try {
    await once(server, "listening");
    const address = server.address();
    if (!address || typeof address === "string")
      throw Error("Missing local port");
    const url = "http://127.0.0.1:" + address.port + mount;
    page.on("pageerror", (err) => errors.push(err.message));
    await page.route(/^https?:/, (route) => {
      if (route.request().url().split("#")[0] === url) return route.continue();
      errors.push("Unexpected request to " + route.request().url());
      return route.abort();
    });
    await page.goto(url);
    await expect(page.locator("main h1")).toHaveText(
      "Would you ship this build?",
    );
    const open = (name: string) =>
      page.getByRole("link", { name, exact: true }).press("Enter");
    const show = (id: string) =>
      expect(page.locator('main[data-exercise="' + id + '"]')).toBeVisible();
    await expect(page.locator("main a").first()).toHaveAccessibleName(
      "Take the five-minute challenge",
    );
    await expect(page.locator("main a").first()).toHaveAttribute(
      "href",
      "#case-review",
    );
    await expect(
      page.getByRole("link", { name: "Trace the architecture", exact: true }),
    ).toHaveAttribute("href", "#system-trace");
    const story = page.getByRole("region", {
      name: "Why I built Release Intelligence",
    });
    await expect(story).toContainText("Built by Erdal Kilic");
    await expect(
      story.getByRole("link", { name: /View on GitHub/ }),
    ).toHaveAttribute(
      "href",
      "https://github.com/kilicerdal/release-intelligence",
    );
    for (const id of [
      "engineering",
      "regression-story",
      "ai-evaluation",
      "payment-focus",
    ]) {
      await expect(story.locator('a[href="#' + id + '"]')).toBeVisible();
    }
    const portfolio = page.getByRole("link", {
      name: "Engineering portfolio",
      exact: true,
    });
    await expect(portfolio).toHaveAttribute("href", "#portfolio");
    await expect(portfolio).toBeInViewport({ ratio: 1 });
    await open("Engineering portfolio");
    await show("portfolio");
    await open("All cases");
    await show("home");
    await open("60-second tour");
    await show("one-minute");
    await expect(page.getByRole("button", { name: "Play tour" })).toBeVisible();
    await page.getByRole("button", { name: "Next scene" }).press("Enter");
    await expect(page.locator("main")).toContainText("10¢ of 11¢");
    await open("Take the five-minute challenge");
    await show("case-review");
    const button = (name: string) =>
      page.getByRole("button", { name, exact: true });
    for (const [chapter, answer] of [1, 0, 2, 1, 1].entries()) {
      if (chapter === 2) {
        for (let step = 0; step < 3; step++)
          await button("Advance transaction").click();
      }
      await page.locator("main .rv-option").nth(answer).click();
      await button(chapter === 4 ? "View my report" : "Next chapter").click();
    }
    await expect(button("Save my report")).toBeVisible();
    await page.reload();
    await expect(page).toHaveURL(url + "#case-review");
    const download = page.waitForEvent("download");
    await button("Save my report").click();
    const saved = JSON.parse(
      await readFile(await (await download).path(), "utf8"),
    );
    expect(saved).toMatchObject({ first: 5, current: 5 });
    expect(
      saved.rows.map(
        (row: { evidence: { offline: string } }) => row.evidence.offline,
      ),
    ).toEqual([
      "#evidence-build",
      "#evidence-assertion",
      "#evidence-refund",
      "#evidence-bill",
      "#evidence-decision",
    ]);
    await open("Back to cases");
    await show("home");
    await open("Review the Java change");
    await show("java");
    // A later animation frame can steal Enter from the next link. Check
    // focus when the result first appears, before any subsequent frame.
    const reveal = await page.evaluateHandle(() => {
      const state = { focused: false };
      const observer = new MutationObserver(() => {
        const result = document.querySelector("[data-result=held]");
        if (!result) return;
        state.focused = document.activeElement === result;
        observer.disconnect();
      });
      observer.observe(document.body, { childList: true, subtree: true });
      return state;
    });
    await page.getByRole("button", { name: "Hold for a test" }).click();
    await expect(page.locator("[data-result=held]")).toBeVisible();
    expect(await reveal.evaluate((state) => state.focused)).toBe(true);
    await reveal.dispose();
    await open("Trace all five builds");
    await show("java-baseline");
    await page.getByRole("link", { name: "Change + test" }).click();
    await expect(page).toHaveURL(url + "#java-regression");
    await page.reload();
    await show("java-regression");
    await expect(page.locator("main")).toContainText(
      "Expected false · Observed true",
    );
    await open("All cases");
    await show("home");
    await open("Compare repairs");
    await show("compare");
    await open("All cases");
    await show("home");
    await open("AI vs. rules");
    await show("ai-challenge");
    await expect(page.locator("[data-answer]")).toHaveCount(0);
    // Legacy deep links must keep working alongside the current first visit.
    await page.evaluate(() => {
      location.hash = "simulator";
    });
    await page.getByRole("button", { name: "Request 2", exact: true }).click();
    await expect(page.locator(".st-result")).toContainText("$25.00 missing");
    await page.locator(".st-nav a[href='#report']").click();
    await expect(page).toHaveURL(url + "#report");
    await expect(page.locator(".st-report")).toContainText("$950.00");
    await page.reload();
    await expect(
      page.getByRole("button", { name: "Download PDF" }),
    ).toBeVisible();
    await page.clock.install();
    await page.evaluate(() => {
      location.hash = "one-minute";
    });
    await show("one-minute");
    const scene = page.locator(".sx-reel");
    await expect(scene).toContainText("Scene 1 of 4");
    await button("Play tour").press("Enter");
    await expect(button("Pause tour")).toBeVisible();
    await page.clock.runFor(15100);
    await expect(scene).toContainText("Scene 2 of 4");
    await button("Pause tour").press("Enter");
    await page.clock.runFor(16000);
    await expect(scene).toContainText("Scene 2 of 4");
    await button("Resume tour").press("Enter");
    await page.clock.runFor(46000);
    await expect(scene).toContainText("Review the repair");
    await button("Replay tour").press("Enter");
    await expect(scene).toContainText("Scene 1 of 4");
    await button("3 · Repair").press("Enter");
    await expect(scene).toContainText("10,001 amounts per build");
    await expect(button("Resume tour")).toBeVisible();
    expect(seen).toEqual(Array(4).fill("GET " + mount));
    expect(errors).toEqual([]);
  } finally {
    server.closeAllConnections();
    await new Promise<void>((resolve) => server.close(() => resolve()));
  }
});

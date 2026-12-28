import { test, expect } from "@playwright/test";
import { readFile } from "node:fs/promises";
import { pathToFileURL } from "node:url";
import { resolve } from "node:path";
test("approval exposes excess credits, repair and handoff preserve the decision", async ({
  page,
}) => {
  await page.goto("/incident");
  const room = page.locator("main.ir");
  await room.getByRole("button", { name: "Approve release" }).click();
  await expect(room).toContainText("$110.00");
  await expect(room).toContainText("No protection");
  await room.getByRole("button", { name: "Total credits" }).click();
  await expect(room).toContainText("Defect detected");
  await room.getByRole("button", { name: "Apply the repair" }).click();
  await expect(room).toContainText("HTTP 409");
  await room.getByRole("button", { name: "Check customer balances" }).click();
  await expect(room).toContainText("10 correction entries");
  await room.getByLabel("Alternative rollout").selectOption("1");
  await expect(room.locator(".ir-score")).toHaveText("$10.00");
  await room.getByRole("link", { name: "Create handoff" }).click();
  const [file] = await Promise.all([
    page.waitForEvent("download"),
    room.getByRole("button", { name: "Download report" }).click(),
  ]);
  const body = await readFile(await file.path(), "utf8");
  for (const s of [
    "Approve release",
    "Recovery",
    "Total credits",
    "PAYMENT-482",
  ])
    expect(body).toContain(s);
  await room.getByRole("button", { name: "Measure test selection" }).click();
  await expect(room.getByRole("status")).toContainText(
    "concurrent, conservation",
  );
});
test("a requested diagnostic holds the release while the old subset misses the defect", async ({
  page,
}) => {
  await page.goto("/incident");
  const room = page.locator("main.ir");
  await room.getByRole("button", { name: "Request a test" }).click();
  await room.getByRole("combobox").selectOption("1");
  await room.getByRole("button", { name: "Run check" }).click();
  await expect(room).toContainText("It missed");
  await page.setViewportSize({ width: 320, height: 800 });
  for (const label of await room.locator(".ir-timeline b").all()) {
    expect(
      await label.evaluate((el) => {
        const range = document.createRange();
        range.selectNodeContents(el);
        return range.getClientRects().length;
      }),
    ).toBe(1);
  }
  await expect(room).toContainText("kept the release off customer accounts");
});
test("a 99.9 percent aggregate can conceal total failure in one cohort", async ({
  page,
}) => {
  await page.goto("/incident#canary");
  const room = page.locator("main.ir");
  await expect(room).toContainText("99.9%");
  await expect(room).toContainText("10 / 10 divergent");
  await room.getByRole("button", { name: "1%", exact: true }).click();
  await expect(room).toContainText("No exposure");
  await room.getByRole("button", { name: "5%", exact: true }).click();
  await expect(room).toContainText("order 240");
  await room.getByRole("button", { name: "Roll back and reconcile" }).click();
  await expect(room).toContainText("$0.00 residual");
  await room.getByRole("button", { name: "View repair" }).click();
  await expect(room).toContainText("Continue");
});
test("the eight blind orders can be scored from credits alone", async ({
  page,
}) => {
  await page.goto("/incident#blind");
  await page.getByRole("button", { name: "Start blind test" }).click();
  const room = page.locator("main.ir");
  for (let i = 1; i <= 8; i++) {
    await expect(room).toContainText("Round " + i + " of 8");
    const amounts = (
      await room.locator(".ir-metrics strong").allTextContents()
    ).map((s) => Math.round(Number(s.slice(1)) * 100));
    const [cap, a, b, actual] = amounts;
    await room
      .getByRole("button", {
        name:
          actual === (a + b <= cap ? a + b : a)
            ? "Accept result"
            : "Flag defect",
      })
      .click();
  }
  await expect(room).toContainText("Your score · 8 / 8");
});
test("portable v8 study and v7 registry work offline and return to the original case", async ({
  page,
}) => {
  const seen: string[] = [];
  page.on("request", (r) => {
    if (/^https?:/.test(r.url())) seen.push(r.url());
  });
  await page.route(/^https?:/, (r) => r.abort());
  await page.goto(
    pathToFileURL(resolve("demo/interactive/index.html")).href + "#incident",
  );
  await page.getByRole("link", { name: "Evidence tour" }).click();
  await expect(page.locator(".ir")).toContainText(
    "10 / 10 passed · Needs review",
  );
  await page.getByLabel("Recorded test run").selectOption("complete");
  await expect(page.locator(".ir")).toContainText("10 / 10 passed · Ready");
  await page.getByRole("button", { name: "Compare releases" }).click();
  await expect(
    page.getByRole("img", { name: "Nine passing tests" }),
  ).toBeVisible();
  await expect(
    page.getByRole("img", {
      name: "Seven matching and three substituted tests",
    }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Question AI confidence" }).click();
  await page.getByRole("button", { name: "4 of 8" }).click();
  await expect(page.getByRole("status")).toContainText("Correct.");
  await page.getByRole("link", { name: "Architecture" }).click();
  await page.getByRole("button", { name: "Introduce a cycle" }).click();
  await expect(page.locator(".ir")).toContainText("ledger → payments");
  await page.getByRole("link", { name: /Original nine-check tour/ }).click();
  await expect(
    page.getByRole("button", { name: "Investigate first" }),
  ).toBeVisible();
  expect(seen).toEqual([]);
});

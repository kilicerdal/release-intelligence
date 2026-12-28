import { test, expect } from "@playwright/test";
import { readFile } from "node:fs/promises";
import report from "../evaluation/signals/report.json";

test("a synthetic timeline explains its score and exports the same inputs", async ({
  page,
}) => {
  await page.goto("/signals?run=14");
  await expect(page.locator(".sig nav [aria-current]")).toHaveText(
    "Risk timeline",
  );
  await expect(page.locator(".sig-number")).toContainText("70");
  await expect(page.locator(".sig-factor strong")).toHaveText([
    "30",
    "30",
    "10",
    "0",
  ]);
  await page.locator(".sig-plot a").nth(2).focus();
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/\/signals\?run=14#timeline\/R4\/R3$/);
  await expect(page.locator(".sig-number")).toContainText("85");
  await expect(page.locator(".sig-plot [aria-current]")).toHaveAccessibleName(
    /R3.*85.*Require channel/,
  );
  await expect(
    page.getByRole("link", { name: "Simulate a payment" }),
  ).toHaveAttribute("href", "/studio?run=14#simulator");
  const download = page.waitForEvent("download");
  await page.getByRole("button", { name: "Download JSON" }).click();
  const result = await download;
  expect(result.suggestedFilename()).toBe("northstar-release-signals.json");
  expect(JSON.parse(await readFile(await result.path(), "utf8"))).toEqual(
    report,
  );
});

test("a reversed repair comparison and client contract use explicit baselines", async ({
  page,
}) => {
  await page.goto("/signals#compare/R3/R4");
  await expect(page.locator(".sig-cases button")).toHaveCount(3);
  await expect(page.locator(".sig-evidence")).toContainText("$950.00");
  await expect(page.locator(".sig-evidence")).toContainText("$975.00");
  await page.getByRole("link", { name: "Swap revisions" }).click();
  await expect(page.locator(".sig-meta")).toContainText("R4 → R3");
  await page.getByRole("button", { name: "Changes only" }).click();
  await expect(page.locator(".sig-cases button")).toHaveCount(9);
  await page.getByRole("button", { name: /Receipt visibility/ }).click();
  await expect(page.locator(".sig-evidence")).toContainText("Arrival 47 ms");
  await page
    .getByRole("navigation", { name: "Release signals" })
    .getByText("API contract")
    .click();
  await expect(page.locator(".sig-change")).toHaveCount(3);
  await page.getByLabel("Contract reference").selectOption("pair");
  await expect(page.locator(".sig-contract")).toContainText(
    "same declared contract",
  );
  await page.getByLabel("Inspect revision").selectOption("R6");
  await expect(page.locator(".sig-contract h2")).toHaveText(
    "No detected breaks",
  );
  await expect(page.locator(".sig-change")).toContainText("Compatible");
});

test("switching from intermittent failures to the first divergence keeps evidence connected", async ({
  page,
}) => {
  await page.goto("/signals#stability/R3/R4");
  await expect(page.locator(".sig-stability h2")).toHaveText(
    "1 intermittent test",
  );
  await expect(page.locator(".sig-reruns [aria-pressed=true]")).toContainText(
    "4 switches",
  );
  await expect(page.locator(".sig-evidence")).toContainText("47 ms");
  await page.locator(".sig-evidence").getByRole("combobox").selectOption("2");
  await expect(page.locator(".sig-evidence")).toContainText("26 ms");
  await page.getByRole("link", { name: "Group the failures" }).click();
  await expect(page.locator(".sig-failures h2")).toContainText(
    "12 failed attempts",
  );
  await expect(page.locator(".sig-evidence")).toContainText("504 → 409");
  await page.getByLabel("Test evidence").selectOption("full");
  await expect(page.locator(".sig-evidence")).toContainText("$1,000.00");
  await page.getByRole("button", { name: /Receipt not yet visible/ }).click();
  await expect(page.locator(".sig-analysis")).toContainText(
    "First observed · R3",
  );
  await page.getByRole("link", { name: "Compare R2 and R3" }).click();
  await expect(page.locator(".sig-cases button")).toHaveCount(1);
  await page.goBack();
  await expect(page.locator(".sig-failures h2")).toContainText(
    "12 failed attempts",
  );
  await page.getByLabel("Inspect revision").selectOption("R6");
  await expect(page.locator(".sig-failures")).toContainText(
    "No failing assertions",
  );
});

test("all signals panels fit a 320px dark viewport with invalid hash recovery", async ({
  page,
}) => {
  await page.setViewportSize({ width: 320, height: 730 });
  await page.addInitScript(() => localStorage.setItem("ri:theme", "dark"));
  await page.goto("/signals#unknown/none/bad");
  await expect(page.locator(".sig nav [aria-current]")).toHaveText(
    "Risk timeline",
  );
  await expect(page.locator(".sig-meta")).toContainText("R3 → R4");
  for (const view of [
    "timeline",
    "compare",
    "contract",
    "stability",
    "failures",
  ]) {
    const link = page.locator('.sig nav a[href^="#' + view + '"]');
    await link.click();
    await expect(link).toHaveAttribute("aria-current", "page");
    await page.evaluate(() => document.fonts.ready);
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth),
    ).toBe(320);
  }
});

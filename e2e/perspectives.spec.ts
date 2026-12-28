import { expect, test, type Page } from "@playwright/test";
import { pathToFileURL } from "node:url";
import { resolve } from "node:path";

const button = (page: Page, name: string) =>
  page.getByRole("button", { name, exact: true });

test("guided decision carries payment, reviewer and recommendation into the brief", async ({
  page,
}) => {
  await page.goto("/studio");
  await button(page, "Guided review").click();
  const dialog = page.getByRole("dialog");
  await dialog.getByRole("button", { name: /^Executive/ }).click();
  await expect(page.locator(".st-guidance")).toContainText("Executive review");
  await button(page, "Investigate first").click();
  await button(page, "Open role view").click();
  await expect(page.locator(".st-exposure")).toContainText(
    "$25.00 excess debit",
  );
  await button(page, "Retry $500.01").click();
  await expect(page.locator(".st-exposure")).toContainText(
    "Same balance, different customer outcome",
  );
  await button(page, "Developer").click();
  await expect(page.locator(".st-guidance")).toContainText("Developer review");
  await expect(page.locator(".st-ledger")).toContainText("504 → 409");
  await button(page, "Partial repair").click();
  await expect(page.locator(".st-source")).toContainText("bank/previous.py");
  await button(page, "Full repair").click();
  await expect(page.locator(".st-source")).toContainText("bank/repaired.py");
  await button(page, "Prepare brief").click();
  await expect(page.locator(".st-report")).toContainText("Investigate first");
  await expect(page.locator(".st-report")).toContainText("$500.01");
  await button(page, "End guide").click();
  await expect(page.locator(".st-guidance")).toHaveCount(0);
});

test("portable QA counts distinct symptoms and keeps the regression set between roles", async ({
  page,
}) => {
  await page.setViewportSize({ width: 320, height: 780 });
  await page.goto(
    pathToFileURL(resolve("demo/interactive/index.html")).href + "#qa",
  );
  await button(page, "Dark mode").click();
  await button(page, "Retry $500.01").click();
  const score = page.locator(".st-exposure");
  await expect(score).toContainText("1 of 2 faults");
  await expect(page.locator(".st-failed")).toHaveCount(2);
  await button(page, "Retry $25").click();
  await expect(score).toContainText("2 of 2 faults");
  for (const role of ["Executive", "Developer", "QA engineer"]) {
    await button(page, role).click();
    await expect(button(page, role)).toHaveAttribute("aria-pressed", "true");
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth),
    ).toBeLessThanOrEqual(320);
  }
  await expect(score).toContainText("3 tests selected");
  await button(page, "Start over").click();
  await button(page, "Reset tour").click();
  await expect(page.locator(".st-case")).toBeVisible();
  await page.goBack();
  await expect(score).toContainText("0 of 2 faults exposed · 1 test selected");
});

test("trace playback separates suggestions from policy and stops an unverified import", async ({
  page,
}) => {
  await page.goto("/studio#architecture");
  const path = page.getByLabel("Evidence path");
  await button(page, "Play flow").click();
  await button(page, "Pause flow").click();
  await button(page, "Reset flow").click();
  await button(page, "Next stage").click();
  await expect(page.locator(".st-event")).toContainText("PostgreSQL");
  await button(page, "Next stage").click();
  await expect(page.locator(".st-event")).toContainText("SET-104");
  await path.selectOption("1");
  await button(page, "3 · AI analysis").click();
  await expect(page.locator(".st-event")).toContainText("no release approval");
  await path.selectOption("2");
  await expect(page.locator(".st-event")).toContainText(
    "Insufficient evidence",
  );
  await expect(page.locator(".st-info")).toContainText("Import stops here");
  await expect(button(page, "Play flow")).toBeDisabled();
  await expect(button(page, "Next stage")).toBeDisabled();
});

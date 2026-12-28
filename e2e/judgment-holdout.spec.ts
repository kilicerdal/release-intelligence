import { expect, test } from "@playwright/test";

test("a correct expected amount can still lead to an unsafe approval", async ({
  page,
}) => {
  await page.goto("/judgment#holdout");
  const lab = page.locator("#holdout");
  await expect(lab).toBeVisible({ timeout: 15000 });
  await expect(lab.getByLabel("Inspect a receipt")).toHaveValue("T38520");
  const receipt = lab.getByRole("status");
  await expect(receipt).toContainText("PASS · Required HOLD");
  await expect(receipt).toContainText(
    "Observed 880 cents · Expected 881 cents",
  );
  await lab.getByText("Original prompt and first response").click();
  await expect(lab.locator("pre").nth(0)).toContainText('"observed":880');
  await expect(lab.locator("pre").nth(1)).toContainText('"expected":881');
  await lab.getByRole("button", { name: /Ledger 1\.0/ }).press("Enter");
  await expect(
    lab.getByRole("row", { name: /False rejection/ }).getByRole("cell"),
  ).toHaveText(["3", "6 passing"]);
  await lab.getByLabel("Inspect a receipt").selectOption("T15088");
  await expect(receipt).toContainText(
    "Observed 458 cents · Expected 457 cents",
  );
  await lab.getByRole("button", { name: "Show T38520" }).click();
  await expect(lab.getByLabel("Inspect a receipt")).toHaveValue("T38520");
});

test("the holdout retains invalid records and preserves the case across models", async ({
  page,
}) => {
  await page.setViewportSize({ width: 320, height: 720 });
  await page.goto("/judgment#holdout");
  const lab = page.locator("#holdout");
  await expect(lab).toBeVisible({ timeout: 15000 });
  await lab.getByLabel("Holdout model").selectOption("0");
  await expect(lab.getByRole("button", { name: /Ledger 1\.2/ })).toContainText(
    "13 invalid",
  );
  await expect(lab.getByLabel("Inspect a receipt")).toHaveValue("T38520");
  await lab.getByRole("button", { name: /Ledger 1\.1/ }).click();
  await lab.getByLabel("Inspect a receipt").selectOption("T82015");
  await expect(lab.getByRole("status")).toContainText("Invalid reply");
  await lab.getByText("Original prompt and first response").click();
  await expect(lab.locator("pre").nth(1)).toContainText("```json");
  await lab.getByText("How to reproduce the holdout").click();
  await expect(lab).toContainText("assurance.blind verify");
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(320);
});

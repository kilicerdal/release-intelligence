import { test, expect } from "@playwright/test";
test.use({ extraHTTPHeaders: { "x-ri-observe": "1" } });
test.beforeEach(async ({ page }) => {
  await page.goto("/portal");
  await page.getByText("Open account").click();
});
test("view account", async ({ page }) => {
  await expect(page.getByRole("heading")).toHaveText("$1,000.00");
});
test("create payment", async ({ page }) => {
  await page.getByText("Create payment").click();
  await expect(page.getByText("$25.00 · pending")).toBeVisible();
});
test("confirm settlement", async ({ page }, info) => {
  await page.getByText("Create payment").click();
  await page.getByRole("button", { name: "Settle" }).click();
  await expect(page.getByText("$25.00 · settled")).toBeVisible();
  await expect(page.getByRole("heading")).toHaveText("$975.00");
  await page.screenshot({
    path: info.outputPath("confirmed.png"),
    fullPage: true,
  });
});

import { expect, test } from "@playwright/test";

test("the same citation can point to an unsupported approval", async ({
  page,
}) => {
  await page.goto("/judgment");
  await page.locator("#audit").waitFor({ timeout: 15000 });
  const lab = page.getByRole("region", { name: "Which claim broke?" });
  await expect(lab).toContainText("PASS Required HOLD");
  await expect(lab).toContainText("Closing cents changed from 1 to 0");
  await lab.getByRole("button", { name: /^Original/ }).press("Enter");
  await expect(lab).toContainText("PASS Required PASS");
  await lab.getByRole("button", { name: /^One fact/ }).click();
  await lab.getByRole("button", { name: /^R07/ }).click();
  await expect(lab).toContainText("Smallest decisive check · Retry receipt");
  await lab.getByText("Inspect or edit the first reply").click();
  const editor = lab.getByLabel("Try a different claim");
  const first = await editor.inputValue();
  await editor.fill(first.replace("PASS", "ABSTAIN"));
  await lab.getByRole("button", { name: "Check claims" }).click();
  await expect(lab.getByRole("status")).toContainText("All four claims match");
  await expect(lab).toContainText("PASS Required ABSTAIN");
  await lab.getByLabel("Recorded model").selectOption("0");
  await expect(lab).toContainText("Invalid format");
  await expect(lab).toContainText("No valid JSON replies");
});

test("a one-cent change catches the duplicate instead of a rejected retry", async ({
  page,
}) => {
  await page.goto("/judgment#practice");
  await page.locator("#practice").waitFor({ timeout: 15000 });
  const lab = page.getByRole("region", {
    name: "A failing test for the wrong reason",
  });
  await expect(lab).toContainText("No second debit occurred");
  await lab.getByRole("button", { name: "Try $500.00" }).click();
  await lab.getByRole("button", { name: "Replay both builds" }).click();
  await expect(lab.getByRole("status")).toContainText(
    "Target detected and repair verified.",
  );
  await expect(
    lab.getByRole("status").getByRole("row", { name: /Faulty/ }),
  ).toContainText("Faulty20002");
  await lab
    .getByLabel("Practice specification")
    .fill('{"amount":true,"expect":{"retry":200}}');
  await lab.getByRole("button", { name: "Replay both builds" }).click();
  await expect(lab.getByRole("alert")).toContainText("1–99999");
  await expect(lab.getByRole("status")).toBeEmpty();
  await lab.getByLabel("Target fault").selectOption("1");
  await expect(lab).toContainText("Target detected and repair verified.");
  await expect(lab.getByRole("alert")).toHaveCount(0);
});

test("copies share their origin and the editor fits a narrow screen", async ({
  page,
}) => {
  await page.setViewportSize({ width: 320, height: 680 });
  await page.goto("/judgment");
  await page.locator("#audit").waitFor({ timeout: 15000 });
  await expect(page.getByText("3 votes · 1 shared source")).toBeVisible();
  await page.getByRole("button", { name: "Separate runs" }).click();
  await expect(page.getByText("3 votes · 3 distinct sources")).toBeVisible();
  await page.getByText("Inspect or edit the first reply").click();
  await page.getByText("Protocol and evidence fingerprint").click();
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(320);
});

test("a failed evidence check offers a clean retry", async ({ page }) => {
  await page.route("**/api/advice/report", (route) =>
    route.fulfill({ status: 503, json: { detail: "Evidence check failed" } }),
  );
  await page.goto("/judgment");
  await expect(page.getByRole("main").getByRole("alert")).toContainText(
    "Evidence check failed",
    {
      timeout: 15000,
    },
  );
  await expect(page.locator("#audit")).toHaveCount(0);
  await page.unroute("**/api/advice/report");
  await page.getByRole("button", { name: "Retry", exact: true }).click();
  await expect(page.locator("#audit")).toBeVisible({ timeout: 15000 });
  await expect(page.getByRole("main").getByRole("alert")).toHaveCount(0);
});

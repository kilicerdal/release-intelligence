import { expect, test } from "@playwright/test";

for (const width of [320, 390, 768, 1360]) {
  test("verify the misleading repair at " + width, async ({ page }) => {
    await page.setViewportSize({ width, height: 880 });
    await page.goto("/");
    await page.getByRole("link", { name: "Compare three versions" }).click();
    const matrix = page.getByRole("table", { name: "Settlement outcomes" });
    await expect(matrix).toContainText("$950.00");
    await expect(matrix).toContainText("$975.00");
    await page.getByRole("link", { name: /\$500.01/ }).click();
    await expect(
      matrix.getByRole("cell", { name: "unconfirmed (failed)", exact: true }),
    ).toHaveCount(2);
    await expect(matrix.getByText("settled", { exact: true })).toHaveCount(1);
    await expect(matrix.getByText("504 → 409")).toHaveCount(2);
    await page.reload();
    await expect(page.locator(".proofPanel")).toContainText("stayed open");
    await page.getByRole("link", { name: /\$1,000.00.*Exact balance/ }).click();
    await expect(matrix.getByText("$0.00", { exact: true })).toHaveCount(3);
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth),
    ).toBeLessThanOrEqual(width);
    const file = page.waitForEvent("download");
    await page.getByText("Export evidence").click();
    expect((await file).suggestedFilename()).toBe("settlement-evidence.json");
  });
}
for (const amount of ["25", "1000"]) {
  test("portal reconciliation after timeout " + amount, async ({ page }) => {
    await page.goto("/portal");
    await page.getByLabel("Settlement version").selectOption("fixed");
    await page.getByRole("button", { name: "Open account" }).click();
    await page.getByLabel("Payment (USD)").fill(amount);
    await page.getByRole("button", { name: "Create payment" }).click();
    await page.getByRole("button", { name: "Simulate timeout" }).click();
    await expect(page.getByRole("article")).toContainText("unconfirmed");
    const balance = amount === "25" ? "$975.00" : "$0.00";
    await expect(page.locator("h1")).toHaveText(balance);
    await page.getByRole("button", { name: "Retry" }).click();
    await expect(page.getByRole("article")).toContainText("settled");
    await expect(page.locator("h1")).toHaveText(balance);
  });
}
test("preview dependencies and unknown paths", async ({ page }) => {
  await page.goto("/workbench#impact");
  await expect(page.getByText("6 affected requirements")).toBeVisible();
  await page.getByRole("button", { name: "Portal contract" }).click();
  await expect(page.getByText("7 affected requirements")).toBeVisible();
  await page.getByRole("button", { name: "Unknown dependency" }).click();
  await expect(page.getByText(/prevents a Ready verdict/)).toBeVisible();
  await page.getByRole("button", { name: "Documentation" }).click();
  await expect(page.getByText(/Documentation-only paths/)).toBeVisible();
});
test("compare one test slot and an exhausted budget", async ({ page }) => {
  await page.goto("/workbench#test-planner");
  await page
    .getByLabel("Change to investigate")
    .selectOption({ label: "inclusive balance boundary" });
  const row = page.locator(".statLine").filter({ hasText: "Exact balance" });
  await expect(row).toContainText("Selected");
  await page.getByLabel("Time limit in milliseconds").fill("0");
  await expect(row).toContainText("Over budget");
  await expect(page.getByText(/Critical checks outside/)).toBeVisible();
});
test("inspect AI rejections and download results", async ({ page }) => {
  await page.goto("/workbench#ai-study");
  await page.getByLabel("Model outcome").selectOption("Rejected");
  await expect(page.locator(".pathLab")).toHaveCount(16);
  await page.locator(".pathLab summary").first().click();
  await expect(page.getByText(/Raw output/).first()).toBeVisible();
  const file = page.waitForEvent("download");
  await page.getByText("Download study").click();
  expect((await file).suggestedFilename()).toBe("selection-study.json");
});
test("recover from a missing comparison", async ({ page }) => {
  await page.route(
    "**/api/comparison",
    (route) =>
      route.fulfill({ status: 409, json: { detail: "Evidence missing" } }),
    { times: 2 },
  );
  await page.goto("/workbench");
  await expect(page.getByText(/Evidence missing/)).toBeVisible();
  await page.unroute("**/api/comparison");
  await page.getByRole("button", { name: "Retry" }).click();
  await expect(page.locator(".proofPanel")).toBeVisible();
});
test("filter the review queue and inspect captured assertions", async ({
  page,
}) => {
  await page.goto("/reviews");
  await page.getByRole("searchbox").fill("recovery");
  const recovery = page
    .locator(".queueBox")
    .getByRole("link", { name: /recovery/i })
    .first();
  await expect(recovery).toHaveAttribute(
    "href",
    /[?&]q=recovery&run=\d+#selected$/,
  );
  await recovery.click();
  await expect(page.getByText("Changes since", { exact: false })).toBeVisible();
  await page.getByText("Review and decide").click();
  await page.getByRole("button", { name: /^Test results( \d+)?$/ }).click();
  await page.getByText("high_50001", { exact: true }).click();
  await expect(page.getByRole("dialog")).toContainText("Business assertions");
  await expect(page.getByRole("dialog")).toContainText("Expected 49999");
});
test.describe("disposable database", () => {
  test.skip(
    process.env.RI_TEST_PRACTICE !== "1",
    "Only write practice decisions on isolated test data",
  );
  test("repeat an allowlisted check without changing the run", async ({
    page,
  }) => {
    await page.goto("/workbench");
    await page.getByLabel("Reviewer").fill("Test operator");
    await page.getByRole("button", { name: "Repeat diagnostic" }).click();
    await expect(page.getByText(/Retry · failure/).first()).toBeVisible();
    await expect(page.getByRole("table")).toContainText("$950.00");
  });
  for (const width of [390, 1360]) {
    test("keyboard hold, repair and approve at " + width, async ({ page }) => {
      await page.setViewportSize({ width, height: 890 });
      await page.goto("/reviews");
      await page
        .getByRole("button", { name: "New practice PR" })
        .press("Enter");
      await expect(page.getByText("Practice review · original")).toBeVisible();
      const original = page.url();
      await page.getByText("Review and decide").press("Enter");
      await page.getByText("Record decision").press("Enter");
      await page.getByText("Hold", { exact: true }).press("Enter");
      await page.getByLabel("Reviewer", { exact: true }).fill("Practice lead");
      await page
        .getByLabel("Rationale")
        .fill("Verify the full balance after retry");
      await page.getByLabel("Follow-up owner").fill("Payments");
      await page.getByLabel("Target date").fill("2027-12-01");
      await page
        .getByLabel("Requested proof")
        .fill("Check for exactly one debit");
      await page.getByText("Save decision").press("Enter");
      await expect(page.getByRole("dialog")).not.toBeVisible();
      await page.goto(original);
      await page
        .getByRole("button", { name: /Run partial repair/ })
        .press("Enter");
      await expect(page.getByText("Practice review · stable")).toBeVisible();
      await expect(page.getByText("Previous decision · Hold")).toBeVisible();
      await page
        .getByRole("button", { name: /Run complete repair/ })
        .press("Enter");
      await expect(page.getByText("Practice review · repaired")).toBeVisible();
      await expect(
        page.locator(".statLine").filter({ hasText: "Resolved" }),
      ).toContainText("SET-104");
      await page.getByText("Review and decide").press("Enter");
      await page.getByText("Record decision").press("Enter");
      await page.getByText("Approve", { exact: true }).press("Enter");
      await page.getByLabel("Reviewer", { exact: true }).fill("Practice lead");
      await page
        .getByLabel("Rationale")
        .fill("Verified one debit across all cases.");
      await page.getByText("Save decision").press("Enter");
      await expect(page.getByRole("dialog")).not.toBeVisible();
      await expect(
        page.getByText("Verified one debit across all cases."),
      ).toBeVisible();
      await page.goto(original);
      await expect(page.getByText("View assessment")).toBeVisible();
      expect(
        await page.evaluate(() => document.documentElement.scrollWidth),
      ).toBeLessThanOrEqual(width);
    });
  }
});

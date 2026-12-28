import { test, expect } from "@playwright/test";
for (const width of [390, 1360]) {
  test("inspect evidence at " + width, async ({ page }) => {
    await page.setViewportSize({ width, height: 860 });
    await page.goto("/");
    await expect(page.getByText("Needs review", { exact: true })).toBeVisible();
    await page
      .locator(".banner")
      .getByRole("link", { name: /Inspect the gap · SET-104/ })
      .click();
    await page.reload();
    await expect(page.getByRole("dialog")).toContainText("exactly one debit");
    await page.getByText("Inspect change").click();
    await expect(page.locator("pre")).toContainText("attempts");
    await page.getByRole("button", { name: /Test results/ }).click();
    await page.getByText("test_completed_replay").click();
    await expect(page.getByRole("dialog")).toContainText("<testcase");
    await page.keyboard.press("Escape");
    await page.getByText("Record decision").click();
    await page.getByText("Approve", { exact: true }).click();
    await expect(page.getByText("Override rationale")).toBeVisible();
    await page.getByText("Save decision").click();
    await expect(page.getByLabel("Reviewer")).toHaveJSProperty(
      "required",
      true,
    );
    await expect(
      page.getByLabel("Follow-up owner and action"),
    ).toHaveJSProperty("required", true);
    await expect(page.getByRole("checkbox")).not.toBeChecked();
    await expect(page.getByRole("dialog")).toBeVisible();
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth),
    ).toBeLessThanOrEqual(width);
  });
}

for (const width of [320, 390, 1360]) {
  test(
    "trace a browser result to the original files at " + width,
    async ({ page }) => {
      await page.setViewportSize({ width, height: 850 });
      await page.goto("/");
      await page.getByRole("button", { name: /^Test results( \d+)?$/ }).click();
      await page.getByText("confirm settlement").click();
      await page.getByRole("button", { name: "settlement.zip" }).click();
      await expect(page.getByText(/SHA-256 verified/)).toBeVisible();
      const file = page.waitForEvent("download");
      await page.getByRole("link", { name: "Download" }).click();
      expect((await file).suggestedFilename()).toMatch(
        /^run-\d+-settlement.zip$/,
      );
      if (width < 820)
        await page.getByLabel("Evidence file").selectOption("settlement.png");
      else await page.getByRole("button", { name: /settlement.png/ }).click();
      await expect(page).toHaveURL(/#files\/settlement.png$/);
      await page.reload();
      await expect(page.getByAltText(/Account portal captured/)).toBeVisible();
      await expect(page.getByText(/SHA-256 verified/)).toBeVisible();
      expect(
        await page.evaluate(() => document.documentElement.scrollWidth),
      ).toBeLessThanOrEqual(width);
      expect(
        await page
          .locator("nav")
          .evaluate((n) => n.scrollWidth - n.clientWidth),
      ).toBeLessThanOrEqual(1);
    },
  );
}
test("block modified browser response", async ({ page }) => {
  await page.route("**/artifacts/settlement.png", (route) =>
    route.fulfill({ body: "wrong" }),
  );
  await page.goto("/#files/settlement.png");
  await expect(page.getByText(/Download blocked/)).toBeVisible();
  await expect(page.getByRole("link", { name: "Download" })).toHaveCount(0);
});

test("follow the changed line into the replay that missed the risk", async ({
  page,
}) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Impact map" }).click();
  await expect(page.getByText("Indirect only")).toBeVisible();
  await expect(page.getByText("0 direct passes")).toBeVisible();
  await expect(page.getByText(/3 of 9 tests executed/)).toBeVisible();
  await page.getByRole("button", { name: /test_completed_replay/ }).click();
  await expect(page.locator(".call .hit")).toHaveCount(1);
  await expect(
    page.locator(".call").filter({ hasText: "/settle" }),
  ).toHaveCount(2);
  await page.keyboard.press("Escape");
  await page.getByRole("button", { name: /SET-103/ }).click();
  await expect(page.getByText("1 direct pass")).toBeVisible();
  await page.reload();
  await expect(page.locator(".summary")).toContainText(
    "Completed payment replay",
  );
  await page.getByRole("button", { name: "All journeys" }).click();
  await page.getByRole("button", { name: /ACC-101/ }).click();
  await expect(page.getByText("Outside this change")).toBeVisible();
});
test("diagnostic evidence never substitutes for the original candidate", async ({
  page,
}) => {
  await page.goto("/");
  await page.getByText("View retry experiment").click();
  await expect(page.getByText("Likely · Product defect")).toBeVisible();
  await expect(page.getByRole("button", { name: "Read only" })).toBeDisabled();
  await page.getByText("test_timeout_retry").click();
  await expect(page.getByRole("dialog")).toContainText("504");
  await expect(page.getByRole("dialog")).toContainText("95000");
  await page.keyboard.press("Escape");
  await page.getByText(/Return to candidate/).click();
  await expect(page.getByText("Passed", { exact: true })).toBeVisible();
});
test("switch to the separately configured project", async ({ page }) => {
  await page.goto("/");
  await page.getByLabel("Project", { exact: true }).selectOption("parcel");
  await expect(page.getByText("Ready", { exact: true })).toBeVisible();
  await expect(page.getByText("SET-104")).toHaveCount(0);
  await page.getByRole("button", { name: "Code changes" }).click();
  await expect(page.locator("pre")).toContainText("grams <= 500");
});
test("inspect evaluation errors and export results", async ({ page }) => {
  await page.goto("/evaluation");
  await page.getByLabel("Case filter").selectOption("Classification misses");
  await expect(page.locator(".cases details")).toHaveCount(2);
  await page.locator(".cases summary").first().click();
  await expect(page.getByText(/Observed · Unknown/).first()).toBeVisible();
  const download = page.waitForEvent("download");
  await page.getByText("Dataset & results").click();
  expect((await download).suggestedFilename()).toBe(
    "release-intelligence-v1.json",
  );
});

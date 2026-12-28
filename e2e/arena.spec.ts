import { test, expect } from "@playwright/test";

test("Compare picks distinguishes a weak citation from credited exposure", async ({
  page,
}) => {
  await page.goto("/arena");
  await expect(page.locator(".arena-case")).toContainText(
    "Only Qwen 2.5 Coder 3B earned credit",
  );
  await expect(page.locator(".arena-state")).toHaveText([
    "No failure",
    "Discovery",
    "No failure",
  ]);
  await page
    .getByRole("combobox", { name: "Case", exact: true })
    .selectOption("14");
  await expect(page).toHaveURL(/#compare\/v4\/14$/);
  await expect(page.locator(".arena-pick").last()).toContainText(
    "No credit despite exposing the fault",
  );
  await expect(page.getByText(/Its citation did not support/)).toBeVisible();
  await page.getByRole("button", { name: "Next disagreement" }).press("Enter");
  await expect(page.locator(".arena-case")).not.toContainText("Case 14");
  await page.goBack();
  await expect(page.locator(".arena-case")).toContainText("Case 14");
});

test("Manual input checks revisions and stays separate from recorded results", async ({
  page,
}) => {
  const remote: string[] = [];
  page.on("request", (r) => {
    if (new URL(r.url()).hostname !== "127.0.0.1") remote.push(r.url());
  });
  await page.goto("/arena#compare/4.2-A/8");
  await expect(page.locator(".arena-case")).toContainText("4.2-A · Case 8");
  await page.getByText("Add a manual AI response").click();
  await page.getByLabel("Product label").selectOption("Claude");
  const prompt = await page.getByLabel("Study prompt").inputValue();
  const { revision } = JSON.parse(prompt.slice(prompt.indexOf("{")));
  const input = page.getByLabel("JSON reply");
  const validate = page.getByRole("button", { name: "Validate and compare" });
  await input.fill(
    JSON.stringify({ test: "replay", line: 1, revision: "wrong" }),
  );
  await validate.click();
  await expect(page.locator(".arena-manual [role=status]")).toHaveText(
    "Stale revision",
  );
  await input.fill(JSON.stringify({ test: "replay", line: 1, revision }));
  await validate.click();
  await expect(page.locator(".arena-manual .arena-pick")).toContainText(
    "Claude",
  );
  await expect(page.locator(".arena-manual .arena-state")).toHaveText(
    "Discovery",
  );
  await expect(input).toHaveValue("");
  await page.getByRole("button", { name: "Next case" }).click();
  await expect(page.locator(".arena-case")).toContainText("Case 9");
  await expect(page.locator(".arena-manual .arena-pick")).toHaveCount(0);
  expect(remote).toEqual([]);
});

test("Mobile budget and history retain readable evidence in dark mode", async ({
  page,
}) => {
  await page.setViewportSize({ width: 360, height: 790 });
  await page.goto("/arena#budget");
  await expect(page.locator(".arena-budget")).toBeVisible();
  await page.getByRole("button", { name: "Switch to dark mode" }).click();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  await expect(page.locator(".arena-chart")).toContainText("24 executions");
  await page.getByText("Timing samples and selection method").click();
  await expect(page.getByText("Pass 5")).toBeVisible();
  await page.getByRole("link", { name: "Case 12", exact: true }).click();
  await expect(page.locator(".arena-case")).toContainText("4.2-A · Case 12");
  await page.getByRole("link", { name: "Reliability history" }).press("Enter");
  await page
    .getByRole("combobox", { name: "Method" })
    .selectOption("qwen3.5:27b");
  await expect(page.locator(".arena-history-row")).toHaveCount(2);
  await expect(page.locator(".arena-history-row").last()).toContainText(
    "1/6 found",
  );
  await page.getByText("How the 4.2-A batch was registered").click();
  await expect(page.getByText("Answers sealed")).toBeVisible();
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBe(true);
});

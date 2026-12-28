import { expect, test } from "@playwright/test";

test("identical passing totals expose three substituted high-value payments", async ({
  page,
}) => {
  await page.goto("/showcase");
  const panel = page.getByRole("region", { name: "Verdict comparison" });
  await expect(panel).toContainText("Needs review");
  await expect(panel).toContainText("10 of 10 passed · Partial");
  const picker = page.getByRole("combobox", { name: "Evidence", exact: true });
  for (const [value, match] of [
    ["0", "10 of 10 passed · Direct coverage"],
    ["1", "7 of 7 passed · Partial"],
    ["2", "$25.00"],
    ["3", "$999.99"],
    ["4", "debits, state"],
    ["5", "504 → 409"],
    ["6", "Insufficient evidence"],
  ]) {
    await picker.selectOption(value);
    await expect(panel).toContainText(match);
  }
  await picker.selectOption("2");
  await panel.getByRole("button", { name: /1,000.00/ }).click();
  await expect(panel).toContainText("high_100000");
  await expect(panel).toContainText("Observed input$25.00");
});

test("live trace follows the payment through the worker, PostgreSQL and the policy", async ({
  page,
}) => {
  await page.goto("/showcase#trace");
  const seen = new Set<string>();
  for (const [key, expected, amount] of [
    ["stable", "Needs review", "$499.99"],
    ["repaired", "Ready", "$499.99"],
    ["original", "Needs review", "$950.00"],
  ]) {
    await page.getByLabel("Provider").selectOption(key);
    await page.getByRole("button", { name: "Run trace" }).click();
    const proof = page.locator("main [aria-live=polite]");
    await expect(proof).toContainText(expected);
    await expect(proof).toContainText(amount);
    const trace = await proof.locator("code").innerText();
    expect(trace).toMatch(/^[a-f0-9]{32}$/);
    seen.add(trace);
    await page.getByRole("button", { name: /PostgreSQL/ }).click();
    await expect(proof).toContainText("private temporary table");
    await page.getByRole("button", { name: /Evidence collector/ }).click();
    await expect(proof).toContainText("assertions.json");
  }
  expect(seen.size).toBe(3);
});

test("random practice reveals the key after each decision and locks the response", async ({
  page,
}) => {
  await page.goto("/showcase#practice");
  await page.getByRole("button", { name: "Start practice" }).click();
  for (let i = 1; i <= 3; i++) {
    await expect(
      page.getByText(new RegExp("Round " + i + " of 3")),
    ).toBeVisible();
    const vote = page.getByRole("button", {
      name: "Needs review",
      exact: true,
    });
    await expect(page.getByText("You chose", { exact: false })).toHaveCount(0);
    await vote.click();
    await expect(page.getByRole("status")).toContainText(
      "You chose Needs review.",
    );
    await expect(vote).toBeDisabled();
    if (i < 3) await page.getByRole("button", { name: "Next round" }).click();
  }
  await page.getByRole("button", { name: "Play again" }).click();
  await expect(page.getByText(/Round 1 of 3/)).toBeVisible();
});

test("three timed tracks stay under manual control and fit the smallest screen", async ({
  page,
}) => {
  await page.setViewportSize({ width: 320, height: 740 });
  await page.goto("/showcase");
  const nav = page.getByRole("navigation", { name: "Walkthrough chapters" });
  for (const [n, len] of [
    [3, 3],
    [5, 5],
    [10, 6],
  ]) {
    await page.getByLabel("Presentation length").selectOption(String(n));
    await page.getByRole("button", { name: "Present", exact: true }).click();
    await page.getByRole("button", { name: "Pause", exact: true }).click();
    await expect(nav.getByRole("link")).toHaveCount(len);
    await expect(page.getByRole("button", { name: "Resume" })).toBeVisible();
    await page.getByRole("button", { name: "End presentation" }).click();
  }
  for (const link of await nav.getByRole("link").all()) {
    const hash = await link.getAttribute("href");
    await link.click();
    await expect(page.locator("main")).toHaveAttribute(
      "data-showcase",
      hash!.slice(1),
    );
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth),
    ).toBeLessThanOrEqual(320);
  }
});

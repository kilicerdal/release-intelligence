import { test, expect } from "@playwright/test";
import library from "../evaluation/v10/library.json";

test("A local replay can pause, inspect its test and switch to a new domain", async ({
  page,
}) => {
  await page.goto("/investigate");
  const bench = page.locator(".ix-dark");
  await page.getByRole("button", { name: "Run comparison" }).click();
  await bench.getByText("Pause").click();
  await expect(page.getByText("BLOCK · Repair passed")).toBeVisible();
  await bench.getByRole("button", { name: "2 · Candidate" }).click();
  await expect(bench).toContainText("$60.00 + $50.00");
  await bench.getByRole("button", { name: "4 · Repair" }).click();
  await expect(bench).not.toContainText("$50.00");
  await page.getByText("Which test caught this?").click();
  await page.getByRole("button", { name: "Ask", exact: true }).click();
  const reply = page.locator(".ix-answer");
  await expect(reply).toContainText("Evidence search · BLOCK");
  await expect(reply).toContainText("ordered credit list");
  await reply.getByText(/lab.py · fixture/).click();
  await expect(reply.locator("pre:visible")).toContainText("6000");
  await page.getByRole("button", { name: /Parcel fees/ }).click();
  await expect(reply).toHaveCount(0);
  await page.getByLabel("Case number").selectOption("79");
  await expect(bench).toContainText("Ready to run");
  await bench.getByText("Run comparison").click();
  await expect(bench).toContainText("Executed locally");
  const download = page.waitForEvent("download");
  await page.getByText("Download investigation").click();
  expect((await download).suggestedFilename()).toBe(
    "release-investigation.zip",
  );
});

test("The same commit trace explains a flag or deployment order failure", async ({
  page,
}) => {
  await page.goto("/investigate#history");
  await page.getByText("Reveal the first failing commit and line").click();
  await expect(page.getByText(/Commit 73 ·/)).toBeVisible();
  await expect(page.getByText("$110.00 credited · BLOCK")).toBeVisible();
  await page.getByLabel("Enforce shared refund limit").check();
  await expect(page.getByText("$60.00 credited · PASS")).toBeVisible();
  await page.getByLabel("Rollout order").selectOption("5");
  await expect(page.getByText(/Peak excess/)).toContainText("$0.00");
  await page.getByLabel("Historical defect").selectOption("2");
  await expect(page.getByText("Original check")).toHaveCount(3);
});

test("All six chapters are readable at 320px, including paired raw model receipts", async ({
  page,
}) => {
  await page.setViewportSize({ width: 320, height: 700 });
  await page.goto("/investigate?run=17");
  const nav = page.getByRole("navigation", { name: "Investigations" });
  for (const id of [
    "case",
    "history",
    "tests",
    "systems",
    "models",
    "project",
  ]) {
    const link = nav.locator('a[href="#' + id + '"]');
    await link.focus();
    await page.keyboard.press("Enter");
    await expect(page.locator("main")).toHaveAttribute(
      "data-investigation",
      id,
    );
    if (id === "tests") {
      await page.getByLabel("Execution evidence").selectOption("0");
      await expect(page.locator(".ix-result")).toContainText("COMPLETE");
      await page.getByLabel("Scenario").selectOption("2");
    }
    if (id === "systems") {
      await page.getByLabel("Migration").selectOption("0");
      await page.getByLabel("Interrupt at").selectOption("3");
      await expect(page.getByText(/Converged/)).toBeVisible();
    }
    if (id === "models") {
      await page.getByLabel("Change one variable").selectOption("3");
      await page.getByLabel("Compare the same receipt").selectOption("2");
      await page.getByText("Original prompt and first reply").first().click();
      await expect(page.locator(".ix-grid pre:visible").last()).toContainText(
        "json",
      );
      await expect(page.getByText("Do not promote")).toBeVisible();
    }
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
      id,
    ).toBe(true);
  }
  await expect(page.getByText("Five-minute guide")).toHaveAttribute(
    "href",
    "/start?run=17",
  );
});

test("Browser-only onboarding distinguishes the defect, the repair and malformed imports", async ({
  page,
}) => {
  await page.goto("/investigate#project");
  const input = page.getByLabel("Open project JSON");
  const imported = { ...library, repo: "example/wizard" };
  const file = (value: unknown) => ({
    name: "private.json",
    mimeType: "application/json",
    buffer: Buffer.from(JSON.stringify(value)),
  });
  await input.setInputFiles(file({ ...imported, pairs: [] }));
  await expect(page.locator("main").getByRole("alert")).toContainText(
    "Could not validate",
  );
  await input.setInputFiles(file(imported));
  await expect(page.getByText("example/wizard")).toBeVisible();
  await page.getByLabel("Head revision").selectOption("0");
  await expect(page.locator("main").getByRole("alert")).toContainText(
    "different commits",
  );
  await page.getByLabel("Head revision").selectOption("2");
  await page.getByText("Map a requirement").click();
  await page.getByLabel("Requirement ID").fill("LOAN-14");
  await page.getByLabel("Requirement title").fill("Boundary & due date");
  await page.getByLabel(/Loan.java/).check();
  await page.getByText("Select all checks").click();
  await page.getByText("Review evidence").click();
  await expect(
    page.getByRole("heading", { name: "MAPPED CHECKS PASSED" }),
  ).toBeVisible();
  for (const [control, fileName] of [
    ["Download report", "investigation.html"],
    ["Export CLI packet", "review.json"],
  ]) {
    const download = page.waitForEvent("download");
    await page.getByText(control).click();
    expect((await download).suggestedFilename()).toBe(fileName);
  }
  await page.getByText("Reset to example").click();
  await page.getByText("Map a requirement").click();
  await page.getByLabel(/Loan.java/).check();
  await page.getByText("Select all checks").click();
  await page.getByText("Review evidence").click();
  await expect(page.getByRole("heading", { name: "BLOCK" })).toBeVisible();
});

test("Keyboard readers can reach and scroll a long execution receipt", async ({
  page,
}) => {
  await page.goto("/investigate");
  await page.getByText("Run comparison").click();
  await page.getByRole("button", { name: "Pause" }).click();
  const summary = page.getByText(
    "Inspect both outputs and the result fingerprint",
  );
  await summary.focus();
  await page.keyboard.press("Enter");
  const receipt = page.locator("main details[open] pre");
  await expect(receipt).toBeVisible();
  await page.keyboard.press("Tab");
  await expect(receipt).toBeFocused();
  await page.keyboard.press("PageDown");
  await expect
    .poll(() => receipt.evaluate((node) => node.scrollTop))
    .toBeGreaterThan(0);
});

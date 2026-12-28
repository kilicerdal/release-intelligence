import { test, expect } from "@playwright/test";

test("Study separates exposed defects from credit and marks the simulated PR", async ({
  page,
}) => {
  await page.goto("/lab");
  await expect(page.getByText(/Simulated PR #184/)).toBeVisible();
  await page.getByRole("link", { name: "AI study", exact: true }).click();
  const outcomes = page.getByRole("table", { name: "First test outcomes" });
  await expect(outcomes.getByRole("columnheader")).toHaveText([
    "Selected by",
    "Defects exposed",
    "Credited discoveries",
  ]);
  await expect(outcomes.getByRole("rowheader")).toHaveText([
    "Rules",
    "Qwen2.5 Coder 3B",
    "Qwen3.5 27B",
  ]);
  await expect(outcomes.getByRole("cell")).toHaveText([
    "9 / 14",
    "9 / 14",
    "3 / 14",
    "3 / 14",
    "4 / 14",
    "3 / 14",
  ]);
  await expect(page.getByText("Case 14 explains the gap.")).toBeVisible();
  const ledger = page.getByRole("region", { name: /Case, Change family/ });
  const case14 = ledger.getByRole("row").filter({
    has: page.getByRole("cell", { name: "#14", exact: true }),
  });
  await expect(
    case14.getByRole("cell", { name: "Rules · 27B (no credit)" }),
  ).toBeVisible();
  await expect(
    ledger.getByRole("cell", { name: "Outside inventory" }),
  ).toHaveCount(3);
  await page.getByText(/All five strategies/).click();
  await expect(
    page
      .getByRole("region", { name: /Method, Seeded defects/ })
      .getByRole("row"),
  ).toHaveCount(6);
});

test("A citation and a failing test answer different questions", async ({
  page,
}) => {
  await page.goto("/lab#study");
  const grades = page.getByRole("region", { name: /Reviewer, Test, Citation/ });
  const scoring = page.getByRole("combobox", {
    name: "Inspect scoring for case",
  });
  await expect(scoring).toHaveValue("3");
  await expect(
    grades.getByRole("row").filter({ hasText: "Rules" }),
  ).toContainText("Priority only");
  await expect(
    grades.getByRole("row").filter({ hasText: "qwen2.5-coder:3b" }),
  ).toContainText("Weak citation");
  await page.getByRole("button", { name: "A useful test rejected" }).click();
  await expect(scoring).toHaveValue("14");
  const rejected = grades.getByRole("row").filter({ hasText: "qwen3.5:27b" });
  await expect(
    rejected.getByRole("cell", { name: "Failed · balance", exact: true }),
  ).toBeVisible();
  await expect(
    rejected.getByRole("cell", { name: "No", exact: true }),
  ).toBeVisible();
  await scoring.selectOption("8");
  await expect(
    grades
      .getByRole("row")
      .filter({ hasText: "qwen2.5-coder:3b" })
      .getByRole("cell", { name: "Yes", exact: true }),
  ).toBeVisible();
});

test("Archived requests, offline controls and supplemental evidence stay separate", async ({
  page,
}) => {
  await page.goto("/lab#study");
  const usage = page.getByRole("region", {
    name: /Method, Trials, Generation requests/,
  });
  await expect(
    usage
      .getByRole("row")
      .filter({ hasText: "qwen3.5:27b" })
      .getByRole("cell", { name: "29", exact: true }),
  ).toBeVisible();
  await expect(
    usage
      .getByRole("row")
      .filter({ hasText: "Selective second opinion" })
      .getByRole("cell", { name: "8", exact: true }),
  ).toBeVisible();
  await page
    .getByText("v4.1 control · Separating overdrafts from retries")
    .click();
  await expect(page.getByText(/0 new model requests/)).toBeVisible();
  const controls = page.getByRole("region", {
    name: /Case, Payment, Expected/,
  });
  await expect(
    controls.getByRole("cell", { name: "-$0.01", exact: true }),
  ).toHaveCount(3);
  await page.getByText("Download evidence and checksums").click();
  const event = page.waitForEvent("download");
  await page.getByRole("link", { name: "v4.1-bridge.json" }).click();
  expect((await event).suggestedFilename()).toBe("v4.1-bridge.json");
});

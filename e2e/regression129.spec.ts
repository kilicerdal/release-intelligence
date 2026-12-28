import { expect, test } from "@playwright/test";
import { readFile } from "node:fs/promises";
import { execFileSync } from "node:child_process";
import report from "../evaluation/v12.11/regression.json";
import rebate from "../evaluation/v12.11/rebate.json";

test("The same revision goes from a green Maven build to a failing boundary test", async ({
  page,
}) => {
  await page.goto("/regression?run=17");
  const board = page.locator("#regression-board");
  const view = page.locator("main");
  const steps = page
    .getByRole("group", { name: "Investigation stage" })
    .getByRole("button");
  await expect(view.getByRole("heading", { level: 1 })).toHaveText(
    "The leap day regression",
  );
  await expect(steps.nth(1)).toHaveAttribute("aria-pressed", "true");
  for (const [i, row] of report.runs.entries()) {
    await steps.nth(i).click();
    await expect(view).toHaveAttribute("data-regression", row.id);
    await expect(board).toContainText(row.statement);
    await expect(board).toContainText(row.decision);
    await expect(view).toContainText(row.revision.slice(0, 12));
    await expect(board).toContainText(
      row.passed + " passed · " + row.failed + " failed",
    );
    await expect(board.getByRole("listitem").nth(1)).toHaveAttribute(
      "data-outcome",
      row.boundary,
    );
    if (row.assertion) {
      await expect(board.locator("[data-comparison]")).toHaveText(
        String(row.assertion.expected) + " → " + String(row.assertion.actual),
      );
      await expect(view.getByRole("table")).toHaveCount(1);
      await expect(
        view.getByText(/@Test void dueDayIsInclusive/),
      ).toBeVisible();
    }
  }
  const calendar = view.getByRole("table");
  await expect(calendar.getByRole("row")).toHaveCount(5);
  for (const d of report.dates) {
    const row = calendar.getByRole("row").filter({ hasText: d.kind });
    await expect(row.getByRole("cell")).toHaveText([
      "On time",
      "Late",
      "On time",
    ]);
    await expect(row.locator("time")).toHaveAttribute("datetime", d.date);
  }
  await page.goBack();
  await expect(view).toHaveAttribute("data-regression", "regression");
  await page.getByRole("button", { name: "Inspect the repair" }).press("Enter");
  await expect(page.locator("#regression-heading")).toBeFocused();
  await expect(board).toContainText("3 · Human review");
  await view
    .getByRole("link", { name: "Release decision", exact: true })
    .click();
  await expect(page).toHaveURL("/decision?run=17");
});

test("Java investigation downloads exactly the independently replayable archive", async ({
  page,
}) => {
  await page.goto("/regression#repair");
  await expect(page.locator("main")).toHaveAttribute(
    "data-regression",
    "repair",
  );
  const event = page.waitForEvent("download");
  await page.getByRole("link", { name: "Download investigation" }).click();
  const download = await event;
  expect(download.suggestedFilename()).toBe("LOAN-14-investigation.zip");
  const bytes = await readFile(await download.path());
  const expected = execFileSync(".venv/bin/python", [
    "-c",
    "from scripts.regression129 import package;import sys;sys.stdout.buffer.write(package())",
  ]);
  expect(bytes.equals(expected)).toBe(true);
});

test("The Java investigation fits a phone with the source, fingerprints and rerun command expanded", async ({
  page,
}) => {
  await page.setViewportSize({ width: 320, height: 780 });
  await page.addInitScript(() => localStorage.setItem("ri:theme", "dark"));
  await page.goto("/regression#baseline");
  await expect(page.locator("main")).toHaveAttribute(
    "data-regression",
    "baseline",
  );
  await page.locator("main details:not([data-strength]) summary").click();
  for (const row of report.runs) {
    await expect(page.locator("main")).toHaveAttribute(
      "data-regression",
      row.id,
    );
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth - innerWidth,
      ),
    ).toBeLessThanOrEqual(0);
    if (row.id !== "repair")
      await page
        .getByRole("button", {
          name: /Inspect the change|See the generated test|Test the changed revision|Inspect the repair/,
        })
        .click();
  }
  await page.reload();
  await expect(page.locator("main")).toHaveAttribute(
    "data-regression",
    "repair",
  );
});

test("Both cases show the positive control, distinct findings and stable expanded test sources", async ({
  page,
}) => {
  await page.setViewportSize({ width: 320, height: 790 });
  await page.goto("/regression?run=17#candidate");
  const view = page.locator("main");
  const board = page.locator("#regression-board");
  await expect(view).toContainText("1 missing test");
  await view.getByRole("button", { name: /Rebate rounding/ }).press("Enter");
  await expect(page).toHaveURL("/regression?run=17#rebate-candidate");
  await expect(view.getByRole("heading", { level: 1 })).toHaveText(
    "The missing rebate cent",
  );
  await view.locator("details:not([data-strength]) summary").click();
  const steps = view
    .getByRole("group", { name: "Investigation stage" })
    .getByRole("button");
  for (const [i, r] of rebate.runs.entries()) {
    await steps.nth(i).press("Enter");
    await expect(view).toHaveAttribute("data-regression", "rebate-" + r.id);
    await expect(board).toContainText(r.statement);
    await expect(board).toContainText(r.decision);
    await expect(board).toContainText(
      r.passed + " passed · " + r.failed + " failed",
    );
    await expect(view.locator("details:not([data-strength])")).toContainText(
      r.testSourceSha256,
    );
    if (r.assertion) {
      await expect(board.locator("[data-comparison]")).toHaveText(
        String(r.assertion.expected) + " → " + String(r.assertion.actual),
      );
      await expect(view).toContainText("@Test void roundHalfUp");
    }
    if (i === 1 || i === 3)
      await expect(view).toContainText(
        i === 1 ? "1 missing test" : "1 failed assertion",
      );
    await expect(view.getByRole("table")).toHaveCount(0);
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth - innerWidth,
      ),
    ).toBeLessThanOrEqual(0);
  }
  await page.goBack();
  await expect(view).toHaveAttribute("data-regression", "rebate-regression");
  await page.reload();
  await expect(board.locator("[data-comparison]")).toHaveText("11 → 10");
  await view.getByRole("button", { name: /Due date/ }).press("Enter");
  await expect(board.locator("[data-comparison]")).toHaveText("false → true");
  await expect(page).toHaveURL("/regression?run=17#regression");
});

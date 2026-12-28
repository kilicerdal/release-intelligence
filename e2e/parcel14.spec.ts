import { expect, test, type Locator, type Page } from "@playwright/test";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";
import study from "../evaluation/v14/java/parcel.json";

const tour =
  pathToFileURL(resolve("demo/interactive/index.html")).href + "#parcel";

async function open(page: Page, route: string, width: number) {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  if (route === tour)
    await page.route(/^https?:/, (request) => {
      errors.push(request.request().url());
      return request.abort();
    });
  await page.setViewportSize({ width, height: 760 });
  await page.goto(route);
  const board = page.locator('section[data-investigation="parcel"]');
  await expect(board).toBeVisible();
  return { board, errors };
}

async function press(board: Locator, name: string) {
  const button = board.getByRole("button", { name, exact: true });
  await button.press("Enter");
  await expect(button).toHaveAttribute("aria-pressed", "true");
}
async function fits(page: Page) {
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth - innerWidth,
    ),
  ).toBeLessThanOrEqual(0);
}

for (const [edition, route] of [
  ["Dashboard", "/challenge#parcel"],
  ["Offline", tour],
] as const) {
  test(
    edition +
      " crosses the four recorded parcel builds and exposes the changed expectation",
    async ({ page }) => {
      const { board, errors } = await open(page, route, 320);
      const table = board.getByRole("table", {
        name: "Maven results for four combinations",
      });
      await expect(table.getByRole("button")).toHaveCount(4);
      for (const [id, label] of [
        ["original", "Original"],
        ["changed", "Code changed"],
        ["expectation", "Test changed"],
        ["masked", "Both changed"],
      ] as const) {
        const run = study.builds[id];
        await press(
          board,
          (run.mavenExit ? "Fail " : "Pass ") + run.passed + " / 3 · " + label,
        );
        const status = board.getByRole("status");
        await expect(status).toContainText(
          run.review.decision === "BLOCK" ? "Block release" : "Human review",
        );
        await expect(status).toContainText("Maven exit " + run.mavenExit);
        const check = run.rows.find((r) => r.grams === 500)!;
        await expect(board.locator("dd")).toHaveText([
          "$5.00",
          check.expected === 800 ? "$8.00" : "$5.00",
          check.actual === 800 ? "$8.00" : "$5.00",
        ]);
        await board
          .getByRole("button", { name: /Inspect source/ })
          .press("Space");
        await expect(board).toContainText(run.revision);
        await expect(board).toContainText(run.testSha256);
        await fits(page);
        await board.getByRole("button", { name: /Hide source/ }).press("Space");
      }
      expect(errors).toEqual([]);
    },
  );

  test(
    edition +
      " prevents green assertion gaps and identifies the additional 501 g case",
    async ({ page }) => {
      const { board, errors } = await open(page, route, 320);
      await press(board, "Inspect the test");
      for (const [name, reason] of [
        ["No assertion", "cannot establish assertion effectiveness"],
        ["Circular assertion", "int expected = Postage.cents(grams)"],
        ["Missing weight", "Required parameter absent"],
        ["Restore the check", "An executed check failed"],
      ]) {
        await press(board, name);
        await expect(board).toContainText(reason);
        await expect(board.getByRole("status")).toContainText("Block release");
        await fits(page);
      }
      await press(board, "Check the fix");
      const table = board.getByRole("table", { name: "Parcel charges" });
      await expect(table.getByRole("rowheader")).toHaveText([
        "499 g",
        "500 g",
        "502 g",
      ]);
      await expect(board.getByRole("status")).toContainText("Human review");
      await press(board, "Add the 501 g test");
      await expect(board.getByRole("status")).toContainText("Block release");
      const extra = table.getByRole("row").filter({ hasText: "501 g" });
      await expect(extra.getByRole("cell")).toHaveText([
        "$8.00",
        "$5.00",
        "Fail",
      ]);
      await expect(board).toContainText(study.additional.test);
      await fits(page);
      await press(board, "Correct the cutoff");
      await expect(extra.getByRole("cell")).toHaveText([
        "$8.00",
        "$8.00",
        "Pass",
      ]);
      await expect(board.getByRole("status")).toContainText("4 of 4 passed");
      expect(errors).toEqual([]);
    },
  );

  test(
    edition + " keeps approval, test lineage and confirmation separate",
    async ({ page }) => {
      const { board, errors } = await open(page, route, 390);
      await press(board, "Review the rule");
      for (const [label, assessment] of [
        ["Unchanged rule", "Accidental change"],
        ["Earlier test", "Outdated test"],
        ["Approved rule", "Intentional change"],
        ["Proposed rule", "Unapproved change"],
      ]) {
        await press(board, label);
        await expect(board).toContainText(assessment);
        await expect(board.getByRole("status")).toContainText(
          assessment === "Intentional change"
            ? "Human review"
            : "Block release",
        );
        await fits(page);
      }
      await press(board, "Trace the history");
      const commits = board.getByRole("group", { name: "Parcel commits" });
      for (const [label, observation] of [
        ["Assertion removed", "lost its assertion"],
        ["500 g removed", "Removed weight · 500 g"],
        ["Check restored", "Added weight · 500 g"],
        ["Split by rate", "4 weight and price pairs retained"],
        ["Methods merged", "4 weight and price pairs retained"],
        ["Method renamed", "Likely rename"],
      ]) {
        await commits
          .getByRole("button", { name: new RegExp(label) })
          .press("Enter");
        await expect(board).toContainText(observation);
        await fits(page);
      }
      await expect(board).toContainText(
        "Review mapping · " + study.rename.mapped,
      );
      await board
        .getByRole("button", { name: "Confirm rename" })
        .press("Space");
      await expect(board).toContainText(
        "Review mapping · " + study.rename.proposed,
      );
      await board
        .getByRole("button", { name: "Undo confirmation" })
        .press("Enter");
      await expect(board).toContainText(
        "Review mapping · " + study.rename.mapped,
      );
      await expect(board).toContainText(study.maintenance.reason);
      expect(errors).toEqual([]);
    },
  );
}

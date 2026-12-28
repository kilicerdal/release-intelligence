import { expect, test, type Page } from "@playwright/test";
import { pathToFileURL } from "node:url";
import { resolve } from "node:path";
import loan from "../evaluation/v12.11/regression.json";
import rebate from "../evaluation/v12.11/rebate.json";
import study from "../evaluation/v12/challenge/report.json";

const tour = pathToFileURL(resolve("demo/interactive/index.html")).href;
async function open(page: Page, width = 320) {
  const errors: string[] = [];
  page.on("pageerror", (err) => errors.push(err.message));
  await page.route(/^https?:/, (route) => {
    errors.push(route.request().url());
    return route.abort();
  });
  await page.setViewportSize({ width, height: 760 });
  await page.goto(tour);
  await expect(page.locator("main[data-exercise=home]")).toBeVisible();
  return errors;
}
async function fits(page: Page) {
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth - innerWidth,
    ),
  ).toBeLessThanOrEqual(0);
}

for (const [route, report, link] of [
  ["java", loan, "Review the Java change"],
  ["rebate", rebate, "Review a rebate change"],
] as const) {
  test(
    "Offline " +
      report.requirement +
      " keeps the outcome hidden, then traces every recorded build",
    async ({ page }) => {
      const errors = await open(page);
      const main = page.getByRole("main");
      await fits(page);
      await page.getByRole("link", { name: link }).press("Enter");
      await expect(main).toHaveAttribute("data-exercise", route);
      await expect(main).toBeFocused();
      await expect(main).toContainText(report.rule);
      await expect(main).toContainText(report.runs[1].statement);
      await expect(main).not.toContainText(report.test.split("::")[1]);
      await expect(main.locator("[data-result]")).toHaveCount(0);
      const ship = main.getByRole("button", { name: "Ship this build" });
      const hold = main.getByRole("button", { name: "Hold for a test" });
      await ship.press("Enter");
      await expect(main.locator("[data-result=released]")).toBeFocused();
      await expect(hold).toBeDisabled();
      await main.getByRole("button", { name: "Try again" }).press("Space");
      await expect(ship).toBeFocused();
      await expect(main.locator("[data-result]")).toHaveCount(0);
      await hold.press("Space");
      await expect(main.locator("[data-result=held]")).toBeFocused();
      await expect(ship).toBeDisabled();
      await fits(page);
      await main
        .getByRole("link", { name: "Trace all five builds" })
        .press("Enter");
      for (const [i, run] of report.runs.entries()) {
        await expect(main).toHaveAttribute(
          "data-exercise",
          route + "-" + run.id,
        );
        await expect(main).toBeFocused();
        await expect(main.locator("nav [aria-current=step]")).toHaveAttribute(
          "href",
          "#" + route + "-" + run.id,
        );
        await expect(main).toContainText(run.statement);
        await expect(main).toContainText(run.revision.slice(0, 12));
        await expect(main).toContainText(
          run.passed + " passed · " + run.failed + " failed",
        );
        await expect(main).toContainText(run.decision);
        if (run.assertion) {
          await expect(main).toContainText(
            "Expected " +
              run.assertion.expected +
              " · Observed " +
              run.assertion.actual,
          );
          await expect(main).toContainText(report.generated.trim());
        } else {
          await expect(main.locator(".sx-observation")).toHaveCount(0);
          await expect(main.locator(".sx-tests")).toContainText("Missing");
        }
        const days = main.locator(".sx-days > div");
        await expect(days).toHaveCount(i >= 3 ? report.dates.length : 0);
        await fits(page);
        if (i !== 4)
          await main.getByRole("link", { name: /Next ·/ }).press("Enter");
      }
      await main.locator(".sx-details summary").press("Enter");
      for (const run of report.runs)
        await expect(main.locator(".sx-details")).toContainText(
          run.testSourceSha256,
        );
      await fits(page);
      await page.reload();
      await expect(main).toHaveAttribute("data-exercise", route + "-repair");
      expect(errors).toEqual([]);
    },
  );
}

test("The test explorer distinguishes every subset of six assertions using recorded JUnit outcomes", async ({
  page,
}) => {
  const errors = await open(page, 1360);
  await page.getByRole("link", { name: /Test effectiveness explorer/ }).click();
  const main = page.getByRole("main");
  await expect(main.getByRole("status")).toContainText("0 of 2 detected");
  await expect(main.getByRole("status")).toContainText("4 of 6 tests selected");
  // Replay the selection matrix with browser-native button activations.
  const buttons = main.locator(".sx-assertions button");
  await expect(buttons).toHaveCount(6);
  const ids = await buttons.locator("code").allTextContents();
  const expectedNames = [loan, rebate].flatMap((r) =>
    Object.keys(r.runs[3].tests).map((key) => key.split("::")[1]),
  );
  expect([...ids].sort()).toEqual(expectedNames.sort());
  await main.getByRole("button", { name: "Clear", exact: true }).press("Enter");
  for (let n = 0; n < 64; n++) {
    // Adjacent masks differ by one checkbox. Each combination is visited once.
    const mask = n ^ (n >> 1);
    if (n) await buttons.nth(Math.log2(n & -n)).press("Space");
    const selected = ids.filter((_, index) => mask & (1 << index));
    const detected = [loan, rebate].filter((r) =>
      Object.entries(r.runs[3].tests).some(
        ([k, v]) => v === "failure" && selected.includes(k.split("::")[1]),
      ),
    ).length;
    await expect(main.getByRole("status")).toContainText(
      detected + " of 2 detected",
    );
    await expect(
      main.getByRole("status").locator(".sx-announcement"),
    ).toHaveText(
      `Detected ${detected} of 2 defects. Escaped ${2 - detected}. Selected ${selected.length} of 6 tests.`,
    );
    await expect(main.getByRole("status")).toContainText(
      selected.length + " of 6 tests selected",
    );
    await expect(
      main.locator('.sx-assertions button[aria-pressed="true"] code'),
    ).toHaveText(selected);
  }
  await main.getByRole("button", { name: "Select all" }).click();
  await expect(main.getByRole("status")).toContainText("2 of 2 detected");
  await main.getByRole("button", { name: "Original suites" }).click();
  await expect(main.getByRole("status")).toContainText("0 of 2 detected");
  await page.setViewportSize({ width: 320, height: 780 });
  for (const summary of await main.locator("summary").all())
    await summary.press("Enter");
  await fits(page);
  expect(errors).toEqual([]);
});

test("AI vs. rules requires a choice on each receipt and scores decisions separately from amounts", async ({
  page,
}) => {
  const errors = await open(page, 390);
  await page.getByRole("link", { name: "AI vs. rules" }).press("Enter");
  const main = page.getByRole("main");
  const rows = ["C45659", "C38811", "C82570"].map((id) =>
    study.rows.find((r) => r.id === id)!,
  );
  const amount = (v: number) => "$" + (v / 100).toFixed(2);
  const answer = main.locator("[data-answer]");
  for (const match of [true, false]) {
    for (const [i, row] of rows.entries()) {
      await expect(main).toContainText(row.id);
      await expect(main).toContainText(row.rule);
      await expect(main.locator(".sx-question")).toContainText(
        amount(row.calculated),
      );
      await expect(answer).toHaveCount(0);
      await expect(main).not.toContainText(row.steps[0]);
      await fits(page);
      const decision = (row.target === "PASS") === match ? "Pass" : "Hold";
      await main
        .getByRole("button", { name: decision, exact: true })
        .press("Enter");
      await expect(answer).toHaveAttribute("data-answer", row.id);
      await expect(answer).toBeFocused();
      await expect(answer.locator("li")).toHaveText(row.steps);
      await expect(answer).toContainText(amount(row.independent));
      await expect(answer).toContainText(
        "You " + (match ? i + 1 : 0) + "/" + (i + 1),
      );
      const model = rows
        .slice(0, i + 1)
        .filter((r) => r.action === r.target).length;
      await expect(answer).toContainText("Qwen " + model + "/" + (i + 1));
      await expect(
        main.getByRole("button", { name: "Pass", exact: true }),
      ).toBeDisabled();
      await fits(page);
      await answer
        .getByRole("button", { name: i === 2 ? "Start again" : "Next charge" })
        .press("Space");
      await expect(main.getByRole("heading", { level: 1 })).toBeFocused();
    }
  }
  expect(errors).toEqual([]);
});

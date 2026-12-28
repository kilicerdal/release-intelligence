import { expect, test } from "@playwright/test";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";
import rebate from "../evaluation/v12.11/rebate.json";

for (const offline of [false, true]) {
  test(
    (offline ? "Offline" : "Dashboard") +
      " architecture maps the same revision through the changed suite and the repair",
    async ({ page }) => {
      const remote: string[] = [];
      if (offline)
        await page.route(/^https?:/, (r) => {
          remote.push(r.request().url());
          return r.abort();
        });
      await page.setViewportSize({ width: 320, height: 840 });
      const root = pathToFileURL(resolve("demo/interactive/index.html")).href;
      await page.goto(
        offline ? root + "#system-trace" : "/architecture?run=17",
      );
      const surface = page.locator('main[data-exercise="system-trace"]');
      const detail = surface.locator("#trace-detail");
      const action = (name: string | RegExp) =>
        surface
          .getByRole("button", { name, exact: typeof name === "string" })
          .press("Enter");
      const fits = async () =>
        expect(
          await page.evaluate(
            () => document.documentElement.scrollWidth <= innerWidth,
          ),
        ).toBe(true);
      for (const [i, name] of [
        "Original tests",
        "Add the assertion",
        "Repair the code",
      ].entries()) {
        const run = rebate.runs[[1, 3, 4][i]];
        await action(name);
        await action(/1 · Change/);
        await expect(detail).toContainText(run.revision.slice(0, 12));
        await expect(detail.locator("code")).toHaveText(
          run.statement
            .replace(".setScale", "\n  .setScale")
            .replace(".intValueExact", "\n  .intValueExact"),
          { useInnerText: false },
        );
        await fits();
        await action("Next · Execute");
        await expect(detail).toContainText(
          run.passed + " passed · " + run.failed + " failed",
        );
        await action("Next · Validate");
        await expect(detail).toContainText(run.testSourceSha256.slice(0, 12));
        await expect(detail).toContainText(
          run.assertion
            ? "Expected 11¢ · observed " + run.assertion.actual + "¢"
            : "No result for the required assertion",
        );
        await fits();
        await action("Next · Decide");
        await expect(detail).toContainText(run.decision);
        await expect(detail).toContainText("exit " + run.gateExit);
        await expect(detail.getByRole("link")).toHaveAttribute(
          "href",
          (offline ? "" : "/regression?run=17") + "#rebate-" + run.id,
        );
        await fits();
      }
      await surface.locator("summary").press("Enter");
      await expect(
        surface.getByRole("link", { name: "Race the refunds" }),
      ).toHaveAttribute("href", offline ? "#race" : "/challenge?run=17#race");
      await surface
        .getByRole("link", { name: "Inspect this build" })
        .press("Enter");
      await expect(
        page.locator(
          offline
            ? 'main[data-exercise="rebate-repair"]'
            : 'main[data-regression="rebate-repair"]',
        ),
      ).toBeVisible();
      expect(remote).toEqual([]);
    },
  );
}

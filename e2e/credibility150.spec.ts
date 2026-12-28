import { expect, test } from "@playwright/test";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";
import rebate from "../evaluation/v12.11/rebate.json";
import { observations } from "../app/challenge/record15";

for (const offline of [true, false]) {
  test(
    (offline ? "Offline" : "Dashboard") +
      " architecture separates reviewer advice from CLI enforcement and opens supporting evidence",
    async ({ page }) => {
      const root = pathToFileURL(resolve("demo/interactive/index.html")).href;
      const architecture = offline
        ? root + "#system-trace"
        : "/architecture?run=17";
      const board = page.locator('main[data-exercise="system-trace"]');
      const detail = board.locator("#trace-detail");
      const call = board.locator(".tr-recommendation");
      await page.setViewportSize({ width: 320, height: 760 });
      for (const [index, name, advice] of [
        [1, "Original tests", "Hold for the missing tie case"],
        [3, "Add the assertion", "Block the underpayment"],
        [4, "Repair the code", "Review the repair and verify who ran it"],
      ] as const) {
        await page.goto(architecture);
        const run = rebate.runs[index];
        await board.getByRole("button", { name, exact: true }).press("Enter");
        await board.getByRole("button", { name: /4 · Decide/ }).press("Enter");
        await expect(call).toContainText(advice);
        await expect(detail).toContainText(run.decision);
        await expect(detail.locator("code")).toHaveText(
          "ri annotate … --enforce · exit " + run.gateExit,
        );
        await expect(detail).toContainText(
          run.diagnostic!.blockers[0] ?? run.diagnostic!.evidence,
        );
        const link = call.getByRole("link");
        const source = observations[index === 1 ? 0 : 1];
        await expect(link).toHaveAttribute(
          "href",
          (offline ? "" : "/challenge?run=17") + "#" + source.id,
        );
        expect(
          await page.evaluate(
            () => document.documentElement.scrollWidth <= innerWidth,
          ),
        ).toBe(true);
        await link.press("Enter");
        await expect(
          page.getByRole("heading", { name: source.title }),
        ).toBeVisible();
        const back = page.getByRole("link", { name: "Trace the architecture" });
        await expect(back).toHaveAttribute(
          "href",
          offline ? "#system-trace" : architecture,
        );
        await back.press("Enter");
        await expect(board).toBeVisible();
      }
    },
  );
}

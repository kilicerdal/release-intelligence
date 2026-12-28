import { expect, test } from "@playwright/test";
import { pathToFileURL } from "node:url";
import { resolve } from "node:path";
import study from "../evaluation/v13.3/strength.json";

const tour = pathToFileURL(resolve("demo/interactive/index.html")).href;
for (const id of ["LOAN-14", "REBATE-7"] as const) {
  const rebate = id === "REBATE-7";
  const evidence = study.cases[id];
  for (const [edition, url] of [
    [
      "Dashboard",
      "/regression?run=17#" + (rebate ? "rebate-" : "") + "regression",
    ],
    ["Offline", tour + (rebate ? "#rebate-" : "#java-") + "regression"],
  ]) {
    test(
      edition +
        " " +
        id +
        " distinguishes a named test from an effective assertion",
      async ({ page }) => {
        const errors: string[] = [];
        page.on("pageerror", (error) => errors.push(error.message));
        if (edition === "Offline")
          await page.route(/^https?:/, (route) => {
            errors.push(route.request().url());
            return route.abort();
          });
        await page.setViewportSize({ width: 320, height: 720 });
        await page.goto(url);
        const panel = page.locator('[data-strength="' + id + '"]');
        const summary = panel.locator("summary");
        await expect(summary).toHaveText("How strong is this test?");
        await expect(panel).not.toContainText("Mutation survived");
        await summary.press("Enter");
        const table = panel.getByRole("table", {
          name: "Recorded mutation results",
        });
        const status = panel.getByRole("status");
        for (const strong of [false, true, false]) {
          const button = panel.getByRole("button", {
            name: strong ? "Assertion present" : "Assertion removed",
          });
          await button.press("Space");
          await expect(button).toHaveAttribute("aria-pressed", "true");
          const variant = strong ? evidence.strong : evidence.weak;
          await expect(panel).toContainText(evidence.test);
          await expect(panel.locator("code")).toHaveText(
            variant.method.trimEnd().replace(/^    /gm, ""),
          );
          await expect(panel).toContainText(
            variant.testSourceSha256.slice(0, 16),
          );
          await expect(status).toContainText(
            strong ? "Mutation detected" : "Mutation survived",
          );
          await expect(table.getByRole("cell")).toHaveText(
            variant.runs.flatMap((r) => [
              String(r.actual) + (rebate ? "¢" : ""),
              r.failed ? "2 / 3 · fail" : "3 / 3",
            ]),
          );
          expect(
            await page.evaluate(
              () => document.documentElement.scrollWidth - innerWidth,
            ),
          ).toBeLessThanOrEqual(0);
        }
        await expect(panel).toContainText(
          rebate ? "10,001 inputs" : "1,098 inputs",
        );
        await expect(
          panel
            .getByRole("table", { name: "Wrong answers in the input range" })
            .getByRole("cell"),
        ).toHaveText([
          "0 wrong",
          rebate ? "500 wrong" : "366 wrong",
          "0 wrong",
        ]);
        if (rebate) {
          await expect(panel).toContainText("1,000 purchases");
          const rounding = panel.getByRole("table", {
            name: "Recorded rebates in cents",
          });
          await expect(rounding.getByRole("rowheader")).toHaveText([
            "104¢",
            "105¢",
            "106¢",
            "115¢",
          ]);
          await expect(rounding.getByRole("cell")).toHaveText([
            "10¢",
            "10¢",
            "10¢",
            "11¢",
            "10¢ (low)",
            "10¢ (low)",
            "11¢",
            "11¢",
            "11¢",
            "12¢",
            "12¢",
            "11¢ (low)",
          ]);
        }
        await summary.press("Space");
        await expect(table).toHaveCount(0);
        await expect(summary).toBeFocused();
        expect(errors).toEqual([]);
      },
    );
  }
}

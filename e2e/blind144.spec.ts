import { expect, test } from "@playwright/test";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";
import report from "../evaluation/v14.3/report.json";

const offline = pathToFileURL(resolve("demo/interactive/index.html")).href;
for (const [surface, route] of [
  ["Dashboard", "/challenge"],
  ["Offline", offline],
]) {
  test.describe(surface + " confidence study", () => {
    test.beforeEach(async ({ page }) => {
      await page.goto(route + "#model-study");
      await expect(
        page.getByRole("heading", { name: "Confusion matrix" }),
      ).toBeVisible();
    });
    test("Every matrix count selects the matching decisions for each baseline", async ({
      page,
    }) => {
      const surface = page.getByRole("region", { name: "Release decisions" });
      const table = surface.getByRole("table");
      for (const [method, label] of [
        ["qwen", "Qwen"],
        ["agreement", "Green test"],
        ["control", "Rule check"],
      ] as const) {
        const button = surface.getByRole("button", {
          name: new RegExp("^" + label),
        });
        await button.click();
        await expect(button).toHaveAttribute("aria-pressed", "true");
        for (const [required, answer, title] of [
          ["PASS", "PASS", "Correct pass"],
          ["PASS", "HOLD", "False hold"],
          ["HOLD", "PASS", "False pass"],
          ["HOLD", "HOLD", "Correct hold"],
        ]) {
          const expected = report.rows.filter(
            (r) => r.answer === required && r[method] === answer,
          );
          const cell = table.getByRole("button", {
            name: new RegExp("^" + expected.length + " " + title),
          });
          await cell.click();
          await expect(cell).toHaveAttribute("aria-pressed", "true");
          const options = surface
            .getByRole("combobox", { name: "Inspect a receipt" })
            .locator("option");
          await expect(options).toHaveCount(expected.length);
          expect(
            (await options.allTextContents()).map((t) => t.split(" ")[0]),
          ).toEqual(expected.map((r) => r.id));
          if (!expected.length)
            await expect(surface).toContainText("No receipts in this cell");
        }
      }
    });
    test("The raw prompt, confidence errors and separate earlier cohort remain inspectable on a phone", async ({
      page,
    }) => {
      await page.setViewportSize({ width: 320, height: 760 });
      const sheet = page.getByRole("region", { name: "Release decisions" });
      const receipt = sheet.getByRole("combobox", {
        name: "Inspect a receipt",
      });
      const high = sheet.getByRole("button", { name: /confident errors/ });
      await high.focus();
      await page.keyboard.press("Enter");
      await expect(high).toHaveAttribute("aria-pressed", "true");
      const wrong = report.rows.filter(
        (r) => r.qwen !== r.answer && r.confidence >= 90,
      );
      await expect(receipt.locator("option")).toHaveCount(wrong.length);
      await sheet.getByText("Inspect this prompt and first reply").click();
      await expect(sheet.locator("code").first()).toHaveText(wrong[0].raw);
      await sheet.getByText("Study design, limits and evidence").click();
      await expect(sheet).toContainText(report.run.manifestSha256);
      await expect(sheet).toContainText(report.run.repliesSha256);
      await sheet
        .getByRole("combobox", { name: "Study sample" })
        .selectOption("earlier");
      await expect(receipt.locator("option")).toHaveCount(3);
      await receipt.selectOption("P11");
      await expect(sheet).toContainText(
        "Confidently wrong · Qwen PASS at 100%",
      );
      await expect(sheet).toContainText(
        "same wrong answer in all three wordings",
      );
      await expect(sheet).toContainText("3/12 unsafe approvals (25%)");
      await expect(sheet).not.toContainText(report.run.manifestSha256);
      expect(
        await page.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth,
        ),
      ).toBe(true);
    });
  });
}

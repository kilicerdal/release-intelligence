import { test, expect } from "@playwright/test";
import protocol from "../evaluation/independent/protocol.json";

test("the strict replay clears prior false alarms and still catches the breaks", async ({
  page,
}) => {
  await page.goto("/signals#contract/R3/R4");
  const study = page.getByRole("region", {
    name: "102 breaks caught, 0 false alarms",
  });
  await expect(study).toContainText("186 regression cases");
  await expect(study).toContainText("knew the outcomes before making the fix");
  const results = study.getByRole("table", { name: "Strict check results" });
  await expect(results.getByRole("columnheader")).toHaveText([
    "Strict check",
    "Original",
    "Current",
  ]);
  const counts = (name: string) =>
    results.getByRole("row").filter({ hasText: name }).getByRole("cell");
  await expect(counts("Real breaks flagged")).toHaveText([
    "102 / 102",
    "102 / 102",
  ]);
  await expect(counts("False alarms")).toHaveText(["84 / 84", "0 / 84"]);
  await expect(counts("Review only")).toHaveText(["37", "0"]);
  const example = study
    .getByRole("table", { name: "Example verdicts" })
    .getByRole("cell");
  await expect(study).toContainText("maxLength/1/1");
  await expect(study.getByRole("heading", { level: 3 })).toHaveText(
    '"f" fits the 2-character limit',
  );
  await expect(example).toHaveText(["breaking", "clear", "review", "clear"]);
  const real = study.getByRole("button", { name: "Real break" });
  await real.focus();
  await page.keyboard.press("Enter");
  await expect(real).toHaveAttribute("aria-pressed", "true");
  await expect(study).toContainText("maxLength/1/3");
  await expect(study.getByRole("heading", { level: 3 })).toHaveText(
    '"foo" exceeds the 2-character limit',
  );
  await expect(example).toHaveText(Array(4).fill("breaking"));
  await page.getByLabel("Inspect revision").selectOption("R6");
  await expect(real).toHaveAttribute("aria-pressed", "true");
  await study.getByText("How the examples were scored").click();
  await expect(study.getByRole("link")).toHaveAttribute(
    "href",
    `${protocol.source}/blob/${protocol.revision}/${protocol.directory}/maxLength.json`,
  );
  await expect(study).toContainText(
    "102 real breaks and cleared 84 compatible changes",
  );
  await expect(study).toContainText("0 comparison errors");
  await page.setViewportSize({ width: 320, height: 730 });
  await study.getByRole("button", { name: "False alarm" }).click();
  await expect(study).toContainText("maxLength/1/1");
  await expect(example).toHaveText(["breaking", "clear", "review", "clear"]);
  await page.evaluate(() => document.fonts.ready);
  expect(
    await study
      .locator("table")
      .evaluateAll((tables) =>
        tables.every(
          (table) =>
            table.getBoundingClientRect().right <=
            table.parentElement!.getBoundingClientRect().right + 1,
        ),
      ),
  ).toBe(true);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(
    320,
  );
});

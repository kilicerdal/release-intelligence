import { expect, test } from "@playwright/test";
import pilot from "../evaluation/v12.2/blind-first/report.json";
import follow from "../evaluation/v12.2/template/report.json";

test("Decision totals keep the historical baseline, failed pilot and follow-up separate", async ({
  page,
}) => {
  await page.goto("/decision#counsel");
  await expect(page.getByText(/The amount is locked/)).toHaveCSS(
    "color",
    "rgb(243, 251, 255)",
  );
  await page.getByRole("button", { name: "Compare AI with rules" }).click();
  await expect(
    page.getByRole("heading", { name: "Did AI improve the decision?" }),
  ).toBeFocused();
  const buttons = page
    .getByRole("group", { name: "Study panel" })
    .getByRole("button");
  for (const [i, panel] of [
    pilot.previous,
    pilot.fresh,
    follow.fresh,
  ].entries()) {
    await buttons.nth(i).click();
    await expect(buttons.nth(i)).toHaveAttribute("aria-pressed", "true");
    for (const key of ["model", "rules", "hybrid"] as const) {
      const card = page.locator('[data-policy="' + key + '"]');
      const score = panel.policies[key];
      await expect(card.locator("b")).toHaveText(String(score.approved));
      await expect(card.locator("dd")).toHaveText(
        [score.unsafe, score.referred, score.unnecessary].map(String),
      );
    }
    if (i === 1)
      await expect(page.getByText(/strict parser rejected/)).toBeVisible();
  }
  await buttons.first().click();
  await expect(
    page.getByText(/Rules and hybrid approved the same 16 charges/),
  ).toBeVisible();
});

test("Blind evidence stays hidden until requested and resets when the receipt changes", async ({
  page,
}) => {
  await page.setViewportSize({ width: 320, height: 810 });
  await page.addInitScript(() => localStorage.setItem("ri:theme", "dark"));
  await page.goto("/decision#counsel");
  const selector = page.getByLabel("Blind receipt");
  const proof = page.locator("#trial-test");
  await expect(selector.locator("option")).toHaveCount(follow.fresh.n);
  const sample = page.getByRole("region", {
    name: "What did the model contribute?",
  });
  for (const idx of [0, 1, 9, 23]) {
    const row = follow.fresh.rows[idx];
    await selector.selectOption(String(idx));
    await expect(proof).toBeHidden();
    await expect(sample).toContainText(row.inputs);
    await expect(sample).toContainText("$" + (row.blind / 100).toFixed(2));
    await sample
      .getByRole("button", { name: "Reveal program and test" })
      .click();
    await expect(proof).toBeVisible();
    await expect(sample).toContainText("$" + (row.correct / 100).toFixed(2));
    if (row.test.suggested)
      await expect(proof).toContainText(
        "$" + (row.test.suggested.faulty / 100).toFixed(2),
      );
    else await expect(proof).toContainText("did not provide a valid");
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth - innerWidth,
      ),
    ).toBeLessThanOrEqual(0);
  }
});

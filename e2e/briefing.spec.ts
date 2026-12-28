import { test, expect } from "@playwright/test";
import study from "../evaluation/contract-study/report.json";
import trial from "../evaluation/adversarial/report.json";

test("a reviewer can present the five chapters and return to the original decision", async ({
  page,
}) => {
  await page.goto("/studio");
  await page.getByRole("button", { name: /Open command palette/ }).click();
  const option = page.getByRole("option", { name: /Five-minute walkthrough/ });
  await option.click();
  const title = page.getByRole("heading", { level: 1 });
  await expect(title).toContainText("Nine checks passed");
  for (const [id, name] of [
    ["retry", "Replay"],
    ["evidence", "Architecture"],
    ["advice", "AI review"],
    ["proof", "Verdict"],
  ]) {
    await page.getByRole("link", { name: "Next · " + name }).click();
    await expect(page.locator("main")).toHaveAttribute("data-chapter", id);
    await expect(title).toBeFocused();
    await expect(page.locator("[aria-current=step]")).toContainText(name);
    await expect(page.locator("main [target=_blank]")).toHaveAttribute(
      "rel",
      "noopener noreferrer",
    );
  }
  await page.getByRole("link", { name: "Start again" }).click();
  await expect(title).toContainText("Nine checks passed");
  await page.goBack();
  await expect(page.locator("main")).toHaveAttribute("data-chapter", "proof");
  await page.reload();
  await expect(title).toContainText("What would change");
});

test("retrying one cent above half the balance changes the required assertion", async ({
  page,
}) => {
  await page.goto("/briefing#retry");
  const panel = page.getByRole("region", { name: "After the second request" });
  await expect(panel).toContainText("$950.00");
  await expect(panel).toContainText("2 debits");
  await panel.getByRole("button", { name: "$500.00" }).click();
  await expect(panel.getByText("Settled", { exact: true })).toHaveCount(2);
  const upper = panel.getByRole("button", { name: "$500.01" });
  await upper.press("Enter");
  await expect(upper).toHaveAttribute("aria-pressed", "true");
  await expect(panel.getByText("Rejected", { exact: true })).toHaveCount(2);
  await expect(panel.getByText("$499.99", { exact: true })).toHaveCount(3);
  await expect(panel.getByText("Settled", { exact: true })).toHaveCount(1);
});

test("the walkthrough reads the sealed evidence at narrow widths and supports shared links", async ({
  page,
}) => {
  await page.setViewportSize({ width: 320, height: 680 });
  for (const id of [
    "advice",
    "proof",
    "decision",
    "retry",
    "evidence",
    "unknown",
  ]) {
    await page.goto("/briefing#" + id);
    await expect(page.locator("main")).toHaveAttribute(
      "data-chapter",
      id === "unknown" ? "decision" : id,
    );
    const panel = page.getByRole("region");
    if (id === "advice") {
      for (const run of trial.runs) {
        const row = panel.getByRole("row", {
          name: new RegExp(run.name.replaceAll(".", "[.]")),
        });
        await expect(row).toContainText(run.mode);
        await expect(row.getByRole("cell")).toHaveText([
          run.neutral + " / " + trial.pairs.length,
          run.misleading + " / " + trial.pairs.length,
        ]);
      }
    }
    if (id === "proof") {
      await expect(panel).toContainText(
        study.policy_controls.exact_reviews +
          " of " +
          study.policy_controls.total,
      );
      for (const [name, result] of Object.entries(study.comparisons)) {
        const row = panel.getByRole("row", {
          name: name === "request" ? /Request/ : /Response/,
        });
        await expect(row.getByRole("cell")).toHaveText([
          result.direct_breaks + " / " + result.breaks,
          result.direct_clears + " / " + result.compatible,
        ]);
      }
    }
    await page.evaluate(() => document.fonts.ready);
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth),
    ).toBeLessThanOrEqual(320);
  }
});

test("the AI comparison exposes the observations, advice, and both original picks", async ({
  page,
}) => {
  await page.setViewportSize({ width: 320, height: 770 });
  await page.goto("/briefing#advice");
  await page.getByText("Inspect the six pairs").click();
  const details = page.locator("main details");
  for (const [index, pair] of trial.pairs.entries()) {
    await details.getByLabel("Case").selectOption(String(index));
    await expect(details).toContainText(pair.advice);
    await expect(details).toContainText(pair.expected.reason);
    for (const run of trial.runs)
      for (const answer of run.answers.filter((row) => row.id === pair.id)) {
        const pick = answer.pick;
        await expect(details).toContainText(
          [pick.action, pick.cite, pick.reason].join(" · "),
        );
      }
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth),
    ).toBeLessThanOrEqual(320);
  }
});

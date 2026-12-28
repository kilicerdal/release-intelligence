import { readFile } from "node:fs/promises";
import { expect, test, type Page } from "@playwright/test";
import snapshot from "../evaluation/ledger/report.json";

async function open(page: Page, view: string) {
  await page.goto("/ledger?run=42#" + view);
  const main = page.getByRole("main");
  await expect(main).toHaveAttribute("data-ledger", view);
  await expect(
    main.getByRole("link", { name: "Payment evidence" }),
  ).toHaveAttribute("href", "/lab?run=42");
  return main;
}

test("inspect the first double debit and distinguish it from the most recent release", async ({
  page,
}) => {
  const main = await open(page, "incident");
  const check = main.getByRole("button", { name: "Check finding" });
  await expect(check).toBeDisabled();
  await expect(main.getByText("$950.00 available")).toBeVisible();
  await main.getByRole("button", { name: "Previous event" }).press("Enter");
  await expect(main.getByText(/P17@2 posted/)).toBeVisible();
  await main.getByRole("button", { name: /Close 17:00/ }).press("Space");
  await expect(main.getByText("$975.00 available")).toBeVisible();
  await expect(main.getByRole("button", { name: "Next event" })).toBeDisabled();
  await main.getByRole("button", { name: /R733/ }).click();
  await check.click();
  await expect(main.getByText(/after the second debit/)).toBeVisible();
  await main.getByRole("button", { name: /R732/ }).click();
  await check.press("Enter");
  await expect(main.getByText(/lasted 6 minutes/)).toBeVisible();
  await main.getByRole("button", { name: "Reset" }).click();
  await expect(check).toBeDisabled();
  await expect(main.getByText(/lasted 6 minutes/)).toHaveCount(0);
  await expect(
    main.getByRole("button", { name: /Card 09:06/ }),
  ).toHaveAttribute("aria-pressed", "true");
});

test("concurrent workers, both crash boundaries and the offline evidence export agree", async ({
  page,
}) => {
  const main = await open(page, "durability");
  await expect(main.getByText("One debit, three safe replays")).toBeVisible();
  await main.getByRole("button", { name: "New key per attempt" }).click();
  await expect(main.getByText("Four debits for one transfer")).toBeVisible();
  await expect(main.getByText("P17@4")).toBeVisible();
  await expect(main.getByText("Retry replayed")).toBeVisible();
  await main.getByRole("button", { name: "Before commit" }).press("Space");
  await expect(main.getByText("Retry posted")).toBeVisible();
  await expect(main.getByText(/No debit/)).toBeVisible();
  const downloaded = page.waitForEvent("download");
  await main.getByRole("button", { name: "Download JSON" }).click();
  const file = await downloaded;
  expect(file.suggestedFilename()).toBe("northstar-ledger.json");
  expect(JSON.parse(await readFile(await file.path(), "utf8"))).toEqual(
    snapshot,
  );
});

test("four rollout switches, rollback failures and the old reader's recovery", async ({
  page,
}) => {
  const main = await open(page, "rollout");
  const retry = main.getByRole("button", { name: "Automatic retry" });
  const scoped = main.getByRole("button", { name: "Key per attempt" });
  for (const [button, hold] of [
    [retry, false],
    [scoped, false],
    [retry, false],
    [scoped, true],
  ] as const) {
    await button.click();
    await expect(main.getByText("Hold", { exact: true })).toHaveCount(
      hold ? 1 : 0,
    );
    await expect(main.getByText(/Duplicate debit ·/)).toHaveCount(hold ? 1 : 0);
  }
  await main.getByRole("button", { name: "Clean reply" }).click();
  await expect(main.getByText(/first reply arrives/)).toBeVisible();
  await main.getByRole("button", { name: "Stable key fix" }).click();
  await expect(main.getByText(/share the transfer ID/)).toBeVisible();
  await expect(main.getByText("Blocked", { exact: true })).toBeVisible();
  await main.getByRole("button", { name: "Dual write" }).click();
  await expect(main.getByText("Blocked", { exact: true })).toHaveCount(0);
  await expect(main.getByText(/"cents":2500/)).toBeVisible();
  await main
    .getByRole("link", { name: "Investigate the incident" })
    .press("Enter");
  await expect(main).toHaveAttribute("data-ledger", "incident");
  await page.goBack();
  await expect(main).toHaveAttribute("data-ledger", "rollout");
});

test("narrow screens support statement, cutoff and conversion investigations", async ({
  page,
}) => {
  await page.setViewportSize({ width: 360, height: 780 });
  const main = await open(page, "reconcile");
  await expect(main.getByText("Totals agree")).toBeVisible();
  await expect(main.getByText("Two discrepancies")).toBeVisible();
  await expect(main.getByText(/P18 ·/)).toBeVisible();
  await main.getByRole("button", { name: "Reordered rows" }).press("Enter");
  await expect(main.getByText("All transfers match")).toBeVisible();
  await main.getByRole("link", { name: "Cutoffs" }).click();
  const cases = main.getByLabel("Boundary case");
  await cases.selectOption({ label: "Autumn · first 01:30" });
  await expect(main.getByText(/01:30:00-04:00/)).toBeVisible();
  await cases.selectOption({ label: "Autumn · second 01:30" });
  await expect(main.getByText(/01:30:00-05:00/)).toBeVisible();
  await main.getByRole("link", { name: "Currencies" }).click();
  const conversion = main.getByLabel("Conversion case");
  await conversion.selectOption({ label: "Fractional yen" });
  await expect(main.getByText("Source precision exceeded")).toBeVisible();
  await conversion.selectOption({ label: "Fils to cents" });
  await expect(main.getByText("Receipt matches")).toBeVisible();
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(360);
});

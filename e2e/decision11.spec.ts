import { readFile } from "node:fs/promises";
import { test, expect } from "@playwright/test";

test("Directory filters by task and keeps the selected run on keyboard launch", async ({
  page,
}) => {
  await page.goto("/start?run=17");
  await page.locator(".directoryTrigger").click();
  const filter = page.getByLabel("Find a workspace");
  await filter.fill("no-matching-workspace");
  await expect(page.getByText(/No workspaces match/)).toBeVisible();
  await filter.fill("guided EXECUTIVE");
  await expect(page.locator(".workspaceDirectory a")).toHaveCount(1);
  await filter.press("Enter");
  await expect(page).toHaveURL("/decision?run=17");
  await expect(page.getByText("Trace the decision")).toBeVisible();
  await page.getByText("Trace the decision").click();
  await expect(
    page.getByText("Inspect flags and rollout order"),
  ).toHaveAttribute("href", "/investigate?run=17#history");
});

test("From the merge to the cent boundary and a downloadable decision", async ({
  page,
}) => {
  await page.setViewportSize({ width: 320, height: 700 });
  await page.addInitScript(() => localStorage.setItem("ri:theme", "dark"));
  await page.goto("/decision");
  const step = async (name: string) => {
    await expect(page.locator("main")).toHaveAttribute("data-decision", name);
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth - innerWidth,
      ),
    ).toBeLessThanOrEqual(0);
  };
  await step("overview");
  await expect(page.locator(".dc-total")).toContainText("$110");
  await page.getByText("Trace the decision").click();
  await step("change");
  await page.getByText("Separate orders").click();
  await expect(page.locator(".dc-note")).toContainText("Each branch");
  await page.getByText("Same order").click();
  await expect(page.locator(".dc-note")).toContainText("$110 against one $100");
  await page.getByText("Next · Assertion").click();
  await step("assertion");
  await page.getByText("Add total credits check").click();
  await expect(page.locator(".dc-note")).toContainText(
    "Fail · $110 exceeds $100",
  );
  await page.getByText("Next · Impact").click();
  await step("impact");
  await page.getByRole("button", { name: "1%", exact: true }).click();
  await expect(page.locator(".dc-numbers")).toContainText("$0.00");
  await page.locator(".dc-plot button").nth(1).click();
  await expect(page.locator(".dc-numbers")).toContainText("$10.00");
  await page.getByText("Next · Repair").click();
  await step("repair");
  const summary = page.getByRole("group", { name: "Review summary" });
  await expect(summary).toContainText("Total check failed");
  await expect(summary).toContainText("5% exposure");
  await page.getByText("Run three controls").click();
  const download = page.waitForEvent("download");
  await page.getByText("Download decision").click();
  const receipt = JSON.parse(
    await readFile(await (await download).path(), "utf8"),
  );
  expect(receipt).toMatchObject({
    candidateDecision: "BLOCK",
    assertion: { excessCents: 1000 },
    exposure: { checkpoint: { percent: 5, differences: 1 } },
  });
  expect(receipt.live.cases.map((r: { repair: number[] }) => r.repair)).toEqual(
    [[6000], [6000, 4000], [6000]],
  );
  expect(receipt.git.branches).toHaveLength(3);
  await page.getByText("Restart", { exact: true }).click();
  await step("overview");
  await page.locator(".dc-steps").getByText("Repair").click();
  await expect(page.getByText("Download decision")).toHaveCount(0);
  await expect(summary).toContainText("100% exposure");
});

test("Missing and altered replays block export, including after a success", async ({
  page,
}) => {
  await page.goto("/decision#repair");
  const endpoint = "**/api/field/run";
  await page.route(endpoint, (r) => r.abort());
  await page.getByText("Run three controls").click();
  await expect(
    page.getByRole("alert").filter({ hasText: "candidate remains blocked" }),
  ).toBeVisible();
  await expect(page.getByText("Download decision")).toHaveCount(0);
  await page.unroute(endpoint);
  await page.getByText("Run three controls").click();
  await expect(page.getByText("Download decision")).toBeVisible();
  await page.route(endpoint, async (r) => {
    const response = await r.fetch();
    const data = await response.json();
    if (data.case === 2) data.repair = [6000, 4001];
    await r.fulfill({ response, json: data });
  });
  await page.getByText("Run again").click();
  await expect(
    page.getByRole("alert").filter({ hasText: "candidate remains blocked" }),
  ).toBeVisible();
  await expect(page.getByText("Download decision")).toHaveCount(0);
});

test("Separate historical from fresh independent recalculations", async ({
  page,
}) => {
  await page.goto("/investigate#models");
  const audit = page.getByRole("region", { name: /repeats the wrong amount/ });
  await expect(audit).toContainText("T62794");
  await expect(audit).toContainText(
    "Observed 167 · Model 167 · Independent 166",
  );
  await audit.getByLabel("Receipt set").selectOption("0");
  const row = audit.locator("[aria-live]");
  await expect(row).toContainText("T46033");
  await expect(row).toContainText("Observed 159 · Model 159 · Independent 160");
  await expect(row).toContainText("Original guard PASS → Recalculation REVIEW");
});

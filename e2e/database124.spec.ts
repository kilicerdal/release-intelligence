import { expect, test } from "@playwright/test";
import { readFile } from "node:fs/promises";

test("The second writer waits in both policies and only the guard enforces the shared cap", async ({
  page,
}) => {
  await page.goto("/decision");
  await page.getByText("Database trials", { exact: true }).click();
  await expect(page).toHaveURL(/#database$/);
  const run = page.getByText("Run 12 trials");
  await expect(page.getByText("Planned sequence")).toBeVisible();
  await expect(page.getByText("Save all trials")).toHaveCount(0);
  await run.click();
  await expect(page.getByText("12 / 12 trials verified")).toBeVisible();
  await expect(page.getByText("Observed sequence")).toBeVisible();
  await expect(page.getByText(/Wait confirmed/)).toHaveCount(2);
  const candidate = page.locator(".rfdb-result").first();
  const repair = page.locator(".rfdb-result").last();
  const total = repair.getByRole("heading");
  await expect(candidate).toContainText("$10.00 over the limit");
  await expect(candidate).toContainText("-$10.00");
  await expect(total).toContainText("$60.00 posted");
  await expect(repair).toContainText("Declined in full");
  await page.getByRole("button", { name: /Portal first/ }).click();
  await expect(total).toContainText("$50.00 posted");
  await expect(page.getByText("02 · Portal writes")).toBeVisible();
  await page.getByRole("button", { name: /Valid split/ }).click();
  for (const row of [candidate, repair]) {
    await expect(row).toContainText("$100.00 posted");
    await expect(row).toContainText("Matches the expected credits");
  }
  await page.getByRole("button", { name: /One cent over/ }).click();
  await expect(candidate).toContainText("$0.01 over the limit");
  await expect(total).toContainText("$40.01 posted");
  await page.getByRole("button", { name: /Wallet first/ }).click();
  await expect(total).toContainText("$60.00 posted");
  const download = page.waitForEvent("download");
  await page.getByText("Save all trials").click();
  const exported = await download;
  expect(exported.suggestedFilename()).toBe("PAYMENT-482-postgres.json");
  const data = JSON.parse(await readFile(await exported.path(), "utf8"));
  expect(data.trials).toHaveLength(12);
  expect(data.trials.map((t: { remaining: number }) => t.remaining)).toEqual([
    -1000, 4000, -1000, 5000, 0, 0, 0, 0, -1, 4000, -1, 5999,
  ]);
  await page.getByText("Inspect the SQL", { exact: false }).click();
  await expect(page.getByText(/pg_blocking_pids/)).toBeVisible();
  for (const width of [320, 390, 768, 1280]) {
    await page.setViewportSize({ width, height: 760 });
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth - innerWidth,
      ),
    ).toBeLessThanOrEqual(0);
  }
});

test("A missing wait in one hidden schedule invalidates the entire trial set", async ({
  page,
}) => {
  await page.addInitScript(() => localStorage.setItem("ri:theme", "dark"));
  await page.goto("/decision#database");
  await page.getByText("Run 12 trials").click();
  const download = page.getByText("Save all trials");
  await expect(download).toBeVisible();
  const endpoint = "**/api/field/refunds";
  await page.route(endpoint, async (route) => {
    const response = await route.fetch();
    if (response.status() === 429) {
      await route.fulfill({ response });
      return;
    }
    const json = await response.json();
    json.trials[11].waitObserved = false;
    await route.fulfill({ response, json });
  });
  await page.getByText("Run again", { exact: true }).click();
  await expect(page.getByText(/evidence is incomplete/)).toBeVisible();
  await expect(download).toHaveCount(0);
  await expect(page.locator(".rfdb-result")).toHaveCount(0);
  await page.unroute(endpoint);
  await page.getByText("Run 12 trials").click();
  await expect(download).toBeVisible();
  await page.getByText("Reset demo").click();
  await page.getByText("Database trials", { exact: true }).click();
  await expect(download).toHaveCount(0);
});

test("A reader cannot run the database experiment", async ({ page }) => {
  await page.route("**/api/field/refunds", (route) =>
    route.fulfill({ status: 403, json: { detail: "reviewer only" } }),
  );
  await page.goto("/decision#database");
  await page.getByText("Run 12 trials").click();
  await expect(page.getByText(/Reviewer access is required/)).toBeVisible();
  await expect(page.getByText("Save all trials")).toHaveCount(0);
});

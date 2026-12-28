import { expect, test } from "@playwright/test";
test("The guide distinguishes the first repair from reconciliation", async ({
  page,
}) => {
  await page.goto("/lab");
  await expect(
    page.getByRole("heading", { name: "Evidence lab" }),
  ).toBeVisible();
  await expect(page.locator(".rl-trace")).toContainText("HTTP 504");
  await page.getByRole("button", { name: "Challenge the repair" }).click();
  await page.getByRole("button", { name: "$500.01" }).click();
  await expect(
    page.getByRole("row").filter({ hasText: "Stable key" }),
  ).toContainText("504 → 409");
  await expect(
    page.getByRole("row").filter({ hasText: "Reconciled" }),
  ).toContainText("Pass");
  await page.getByRole("button", { name: "Restart" }).click();
  await expect(page.getByText("Verified retry")).toBeVisible();
});
test("Anonymous preferences precede answers and the independent diagnostic", async ({
  page,
}) => {
  await page.goto("/lab#review/8/study");
  await page.getByRole("button", { name: "Seal and compare" }).click();
  await expect(page.locator(".rl-option")).toHaveCount(2);
  await expect(page.getByText("qwen3.5:27b", { exact: true })).toHaveCount(0);
  await page.getByRole("button", { name: /Two lost responses/ }).click();
  await expect(page.getByText("qwen3.5:27b", { exact: true })).toBeVisible();
  await expect(page.getByText("A test exposed the defect")).toBeVisible();
  await page.getByRole("button", { name: "Reset session" }).click();
  await expect(page.getByText("qwen3.5:27b", { exact: true })).toHaveCount(0);
  await expect(
    page.getByRole("button", { name: "Seal and compare" }),
  ).toBeVisible();
});
test("A shared miss is preserved separately from the study", async ({
  page,
}) => {
  await page.goto("/lab#review/8/pilot");
  await page.getByRole("button", { name: "Seal and compare" }).click();
  await expect(page.locator(".rl-option")).toHaveCount(1);
  await page.getByRole("button", { name: /Completed replay/ }).click();
  await expect(
    page.getByText("The selections missed the defect"),
  ).toBeVisible();
  await expect(
    page.getByRole("row").filter({ hasText: "Diagnostic" }),
  ).toContainText("$950.00");
});
test("A response cannot cross revisions. Manual critique has its own score", async ({
  page,
}) => {
  const network: string[] = [];
  page.on("request", (r) => {
    if (
      !r.url().startsWith(`http://127.0.0.1:${process.env.RI_WEB_PORT || 3000}`)
    )
      network.push(r.url());
  });
  await page.goto("/lab#review/16/practice");
  await page.getByText("Packet, schema and privacy").click();
  const prompt = await page.locator("details pre").first().innerText();
  const { revision } = JSON.parse(prompt.slice(prompt.indexOf("{")));
  await page.getByText("Add a manual response").click();
  await page.getByLabel("Destination").selectOption("GitHub Copilot");
  const input = page.getByLabel("JSON reply");
  await input.fill(
    JSON.stringify({ test: "funds", line: 1, revision: "stale" }),
  );
  await page.getByRole("button", { name: "Validate and store" }).click();
  await expect(page.getByText("Stale revision")).toBeVisible();
  await input.fill(JSON.stringify({ test: "funds", line: 1, revision }));
  await page.getByRole("button", { name: "Validate and store" }).click();
  await expect(page.getByText("Stored · GitHub Copilot")).toBeVisible();
  await page.getByRole("button", { name: "Seal and compare" }).click();
  await page.getByRole("button", { name: /Insufficient funds/ }).click();
  await expect(page.getByText("Manual · unverified origin")).toBeVisible();
  await page
    .getByText("Challenge the result with Claude or another reviewer")
    .click();
  await page.getByLabel("Counterexample JSON").fill(
    JSON.stringify({
      revision,
      scenario: { amount: 100001, timeouts: [false] },
      expected_state: "pending",
      invariant: "balance",
    }),
  );
  await page.getByRole("button", { name: "Verify claim" }).click();
  await expect(
    page.getByRole("heading", { name: "Contradicted" }),
  ).toBeVisible();
  expect(network).toEqual([]);
});
test("Weak controls block promotion. Full replay produces three test drafts", async ({
  page,
}) => {
  await page.goto("/lab#replay/8");
  await page.getByLabel("Assert the final balance").uncheck();
  await page.getByRole("button", { name: "Run three versions" }).click();
  await expect(page.getByText("Evidence is incomplete")).toBeVisible();
  await expect(page.getByText("Keep this regression")).toHaveCount(0);
  await page.getByLabel("Assert the final balance").check();
  await page.getByRole("button", { name: "Run three versions" }).click();
  await expect(page.getByText("Keep this regression")).toBeVisible();
  for (const cmd of ["pytest", "REST Assured", "Playwright"]) {
    await page.getByLabel("Test language").selectOption(cmd);
    await expect(page.locator(".rl pre")).toContainText("97500");
  }
});
test("Shadow policy and rollout can run without release actions", async ({
  page,
}) => {
  await page.goto("/lab#policy");
  await expect(page.getByText("2 decisions changed")).toBeVisible();
  await page.getByText("Try freshness alone").click();
  const proposed = page
    .getByRole("region", { name: /^Policy, Missed defects/ })
    .getByRole("row")
    .filter({ has: page.getByRole("cell", { name: "Proposed", exact: true }) });
  await expect(proposed.locator(".rl-cell")).toHaveText([
    "Proposed",
    "3",
    "2",
    "16",
  ]);
  await page.getByRole("button", { name: "Run simulation" }).click();
  await expect(
    page.getByText("Simulated traffic · Just executed"),
  ).toBeVisible();
  await expect(
    page.getByRole("row").filter({ hasText: "Failure" }),
  ).toHaveCount(1);
});
test("TypeScript receipt validator rejects incorrect units on an HTTP 200", async ({
  page,
}) => {
  await page.goto("/lab#reliability");
  await page.getByText("Consumer compatibility matrix").click();
  await page.getByRole("button", { name: "Check receipt validator" }).click();
  await expect(
    page.getByRole("columnheader", { name: "TypeScript validator" }),
  ).toBeAttached();
  const bad = page.getByRole("row").filter({ hasText: "wrong-unit" });
  await expect(bad).toHaveCount(2);
  for (const r of await bad.all())
    await expect(r.getByRole("cell", { name: "Blocked" })).toHaveCount(2);
});
for (const width of [320, 768, 1440])
  test("All evidence pages fit " + width, async ({ page }) => {
    await page.setViewportSize({ width, height: 940 });
    for (const [key, target] of Object.entries({
      story: ".rl-cover",
      review: ".rl-code",
      study: ".rl-bars",
      replay: ".rl-attempt",
      reliability: ".rl-pad details",
      policy: ".rl-options",
    })) {
      await page.goto("/lab#" + key);
      await page.locator(target).first().waitFor();
      await expect(
        page.locator('.rl-tabs [aria-current="page"]'),
      ).toHaveAttribute("href", "#" + key);
      expect(
        await page.evaluate(
          () => document.documentElement.scrollWidth - innerWidth,
        ),
      ).toBe(0);
    }
  });
test("A reviewer can save a scoped practice decision", async ({ page }) => {
  await page.goto("/lab#replay/8");
  await page.getByRole("button", { name: "Run three versions" }).click();
  await page.getByText("Human review · Create a practice receipt").click();
  await page.getByLabel("Fictional reviewer").fill("Demo reviewer");
  await page
    .getByLabel("Decision rationale")
    .fill("The balance falls twice for a single payment.");
  await page.getByRole("button", { name: "Verify and create receipt" }).click();
  await expect(page.getByText("Hold candidate · Demo reviewer")).toBeVisible();
  const file = page.waitForEvent("download");
  await page.getByRole("button", { name: "Download receipt" }).click();
  expect((await file).suggestedFilename()).toBe("practice-review.json");
});

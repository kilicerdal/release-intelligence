import { test, expect, type Page } from "@playwright/test";
import { execFileSync } from "node:child_process";
import { readFile } from "node:fs/promises";
import sample from "../evaluation/v12.4/review.json";

async function exportFile(page: Page) {
  await page.getByText("Run three controls").click();
  const wait = page.waitForEvent("download");
  await page.getByText("Download decision").click();
  const file = await wait;
  const path = await file.path();
  const verified = JSON.parse(
    execFileSync(
      ".venv/bin/python",
      ["-m", "scripts.check_review", path, "--json"],
      { encoding: "utf8" },
    ),
  );
  const contents = await readFile(path, "utf8");
  const receipt = JSON.parse(contents);
  expect(verified.verification).toBe("VERIFIED");
  expect(verified.checksum).toBe(receipt.checksum);
  return { contents, receipt, verified };
}
async function importFile(page: Page, data: string | Buffer) {
  await page.getByLabel("Saved decision JSON").setInputFiles({
    name: "saved-decision.json",
    mimeType: "application/json",
    buffer: Buffer.from(data),
  });
}

test("Omitting an assertion and seeing it fail produce distinct independently verifiable decisions", async ({
  page,
}) => {
  await page.goto("/decision#repair");
  const direct = await exportFile(page);
  expect(direct.verified.totalCredits).toBe("OMITTED");
  expect(direct.receipt.review.outcome).toBe("INCOMPLETE");
  await page.getByText("Reset demo").click();
  await page.getByText("Trace the decision").click();
  await page.getByText("Next · Assertion").click();
  await page.getByText("Add total credits check").click();
  await page.getByText("Next · Impact").click();
  await page.getByText("Next · Repair").click();
  const traced = await exportFile(page);
  expect(traced.receipt.review.outcome).toBe("FAIL");
  expect(traced.verified.totalCredits).toBe("FAIL");
  expect(
    traced.receipt.review.checks.map((r: { outcome: string }) => r.outcome),
  ).toEqual(["PASS", "PASS", "PASS", "FAIL"]);
  expect(traced.receipt.live).toEqual(direct.receipt.live);
  expect(traced.verified.checksum).not.toBe(direct.verified.checksum);
  await page.getByText("Open review").click();
  await importFile(page, direct.contents);
  await page.getByText("Restore review", { exact: true }).click();
  await expect(page.getByText("Total check omitted")).toBeVisible();
  await expect(page.getByText("Download decision")).toHaveCount(0);
});

test("A saved decision restores the comparison, selection and exposure without treating saved results as live", async ({
  page,
}) => {
  await page.goto("/decision?run=17#change");
  await page.getByText("Separate orders", { exact: true }).click();
  await page.getByText("Next · Assertion").click();
  await page.getByText("Add total credits check").click();
  await page.getByText("Next · Impact").click();
  await page.locator(".dc-plot button").nth(1).click();
  await page.getByText("Next · Repair").click();
  const before = await exportFile(page);
  await page.getByText("Reset demo").click();
  await page.getByText("Open review").click();
  await page.setViewportSize({ width: 320, height: 720 });
  const posted: string[] = [];
  page.on("request", (r) => {
    if (r.method() === "POST") posted.push(r.url());
  });
  await importFile(page, before.contents);
  await expect(page.getByText("Verified saved review")).toBeVisible();
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth - innerWidth,
    ),
  ).toBe(0);
  await page.getByText("Restore review", { exact: true }).click();
  await expect(page).toHaveURL(/\?run=17#repair$/);
  await expect(page.getByText("Download decision")).toHaveCount(0);
  const summary = page.getByRole("group", { name: "Review summary" });
  await expect(summary).toContainText("Total check failed");
  await expect(summary).toContainText("5% exposure");
  await expect(summary).toContainText("Live replay pending");
  await page.locator(".dc-steps").getByText("Change").click();
  await expect(
    page.getByText("Separate orders", { exact: true }),
  ).toHaveAttribute("aria-pressed", "true");
  await page.locator(".dc-steps").getByText("Repair").click();
  expect(posted).toEqual([]);
  const repeated = await exportFile(page);
  expect(repeated.contents).toBe(before.contents);
});

test("A prior format stays read-only and bad files cannot restore stale evidence", async ({
  page,
}) => {
  await page.goto("/decision#review");
  const restore = page.getByText("Restore review", { exact: true });
  await importFile(page, JSON.stringify(sample));
  await expect(restore).toBeVisible();
  const legacy: Record<string, unknown> = {
    ...sample,
    format: "ri-guided-review-1",
  };
  delete legacy.checksum;
  delete legacy.review;
  await importFile(page, JSON.stringify(legacy));
  await expect(page.getByText(/Those choices are unknown/)).toBeVisible();
  await expect(restore).toHaveCount(0);
  const data = JSON.stringify(sample);
  for (const bad of [
    data.replace('"selected":true', '"selected":false'),
    data.replace('"FAIL"', '"PASS"'),
    data.replace('"format":', '"format":null,"format":'),
    data.replace(/10000/, "1e4"),
    data.replace(sample.checksum, "0".repeat(64)),
    data.replace("SAME_ORDER", "SEPARATE_ORDERS"),
    data.replace('"case":0', '"case":false'),
    "not JSON",
    Buffer.alloc(32769),
  ]) {
    await importFile(page, data);
    await expect(restore).toBeVisible();
    await importFile(page, bad);
    await expect(page.getByText("Decision not restored.")).toBeVisible();
    await expect(restore).toHaveCount(0);
  }
});

import { expect, test, type Page } from "@playwright/test";
import { spawnSync } from "node:child_process";
import { createHash } from "node:crypto";
import { readFile } from "node:fs/promises";
import library from "../evaluation/v10/library.json";

async function setup(page: Page, headCount: number, missing: boolean) {
  const report = Object.fromEntries(
    Array.from({ length: headCount }, (_, i) => [
      "Case::check" + String(i).padStart(4, "0"),
      "passed",
    ]),
  );
  const file = {
    ...library,
    repo: "local/fixture",
    revisions: library.revisions.map((r, n) => ({
      ...r,
      tests:
        n === 1
          ? report
          : n === 0 && missing
            ? { "z::required": "passed" }
            : {},
    })),
  };
  await page.goto("/investigate#project");
  await page.getByLabel("Open project JSON").setInputFiles({
    name: "private.json",
    mimeType: "application/json",
    buffer: Buffer.from(JSON.stringify(file)),
  });
  await expect(page.getByText("local/fixture")).toBeVisible();
  await page.getByText("Map a requirement").click();
  await page.getByLabel("Requirement ID").fill("LOAN-14");
  await page.getByLabel("Requirement title").fill("Return on the due date");
  await page.getByLabel(/Loan.java/).check();
}
async function download(page: Page, button: string) {
  const file = page.waitForEvent("download");
  await page.getByText(button).click();
  return (await file).path();
}
async function replay(page: Page, exit: 1 | 3) {
  const path = await download(page, "Export CLI packet");
  const result = spawnSync("./ri", ["analyze", "--packet", path, "--enforce"], {
    encoding: "utf8",
    timeout: 10000,
  });
  expect(result.status, result.stderr).toBe(exit);
  const review = JSON.parse(result.stdout);
  expect(review.comparison.checkedAgainstGit).toBe(false);
  if (exit === 1) expect(review.findings[0].tests).toEqual(["z::required"]);
  else expect(review.findings).toEqual([]);
  return JSON.parse(await readFile(path, "utf8"));
}
for (const total of [499, 500, 501]) {
  test(
    "Select all retains a missing final test across " + total + " checks",
    async ({ page }) => {
      await setup(page, total - 1, true);
      await page.getByText("Select all checks").click();
      await expect(
        page.getByText(total + " of " + total + " selected", { exact: true }),
      ).toBeVisible();
      await page.getByLabel("Show checks").selectOption("missing");
      await expect(page.getByLabel(/z::required/)).toBeChecked();
      await page.getByText("Review evidence").click();
      await expect(page.getByRole("heading", { name: "BLOCK" })).toBeVisible();
      await expect(page.getByText("z::required")).toBeVisible();
      const packet = await replay(page, 1);
      expect(packet.schema).toBe("ri-review-2");
      expect(packet.policy.requirements[0].tests).toHaveLength(total);
      expect(packet.policy.requirements[0].tests.at(-1)).toBe("z::required");
      const [base, head] = library.revisions;
      expect(packet.revision).toBe(head.id);
      const digest = createHash("sha256")
        .update(
          JSON.stringify([
            "ri-review-2",
            "local/fixture",
            base.id,
            head.id,
            ["src/main/java/library/Loan.java"],
          ]),
        )
        .digest("hex");
      expect(packet.comparison).toEqual({
        base: base.id,
        head: head.id,
        digest,
      });
      const html = await readFile(
        await download(page, "Download report"),
        "utf8",
      );
      expect(html).toContain(digest);
      expect(html).toContain("z::required");
    },
  );
}

test("A filtered page never shrinks Select all and the full 501-test report survives export", async ({
  page,
}) => {
  await page.setViewportSize({ width: 320, height: 720 });
  await setup(page, 501, false);
  await page.getByText("Next checks").click();
  await expect(page.getByText("Showing 101–200 of 501")).toBeVisible();
  await page.getByLabel("Find by class or test name").fill("check0500");
  await page.getByText("Add 1 matching").click();
  await expect(
    page.getByText("1 of 501 selected", { exact: true }),
  ).toBeVisible();
  await page.getByText("Select all checks").click();
  await expect(
    page.getByText("501 of 501 selected", { exact: true }),
  ).toBeVisible();
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBe(true);
  await page.getByText("Review evidence").click();
  await expect(
    page.getByRole("heading", { name: "MAPPED CHECKS PASSED" }),
  ).toBeVisible();
  await expect(
    page.getByText(/Execution identity remains unverified/),
  ).toBeVisible();
  const packet = await replay(page, 3);
  expect(packet.report.match(/<testcase /g)).toHaveLength(501);
  expect(packet.policy.requirements[0].tests).toHaveLength(501);
});

test("Selection includes every check in a 3,000-result head and a baseline-only case", async ({
  page,
}) => {
  await setup(page, 3000, true);
  await page.getByText("Select all checks").click();
  await expect(
    page.getByText("3001 of 3001 selected", { exact: true }),
  ).toBeVisible();
  await page.getByText("Clear selection").click();
  await expect(page.getByText("Review evidence")).toBeDisabled();
  await page.getByLabel("Show checks").selectOption("missing");
  await page.getByText("Add 1 matching").click();
  await page.getByText("Review evidence").click();
  await expect(page.getByRole("heading", { name: "BLOCK" })).toBeVisible();
  await expect(page.getByText(/1 of 3001 selected/)).toBeVisible();
});

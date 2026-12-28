import { expect, test } from "@playwright/test";
import { readFile } from "node:fs/promises";
import { execFileSync } from "node:child_process";
import report from "../evaluation/research/report.json";
import raw from "../evaluation/research/local-1.json";
import { storageKey } from "../app/research/model";

test("strict output, calibration and matched perturbations stay tied to the selected case", async ({
  page,
}) => {
  await page.goto("/research");
  const small = page.getByRole("region", { name: "Qwen 2.5 Coder 3B" });
  const large = page.getByRole("region", { name: "Qwen 3.5 27B" });
  const review = page.getByRole("region", { name: "Evidence review" });
  await expect(large).toContainText("4 / 8 exact");
  await large.getByText("Confidence and abstention").click();
  await expect(large).toContainText("0.50031");
  await small.getByText("Confidence and abstention").click();
  await expect(small).toContainText("Markdown fences");
  await review.getByText("Original replies (1)").first().click();
  await expect(review.locator("pre").first()).toHaveText(
    raw.results[2].turns[0].response,
  );
  await page.getByRole("button", { name: "Reverse order" }).press("Enter");
  await expect(large).toContainText("5 / 8 exact");
  await expect(review).toContainText("ABSTAIN · A · GAP");
  await large.getByRole("button", { name: /S6/ }).click();
  await page.getByRole("button", { name: "Prior context" }).click();
  await expect(large).toContainText("6 / 8 exact");
  await expect(review).toContainText("S6 · A zero balance is valid");
  await expect(review).toContainText("PASS · B · VERIFIED");
  await page.getByRole("button", { name: "Repeat", exact: true }).click();
  await expect(large).toContainText("4 / 8 exact");
  await expect(review).toContainText("HOLD · B · LEDGER");
  await page.getByRole("link", { name: "Investigations", exact: true }).click();
  await expect(page.locator("h1")).toBeFocused();
  await expect(review).toContainText("Current evidence unopened");
  await large.getByRole("button", { name: /S1/ }).click();
  await expect(review).toContainText("Requests · B");
  const file = page.waitForEvent("download");
  await page.getByRole("button", { name: "Study JSON" }).click();
  const study = JSON.parse(await readFile(await (await file).path(), "utf8"));
  expect(study.report.seal).toBe(report.seal);
  expect(study.first).toEqual(raw);
});

test("adding debit identity catches the surviving fault and exposes equal detection sets", async ({
  page,
}) => {
  await page.goto("/research#suite");
  const plan = page.getByRole("region", { name: "Minimum regression plan" });
  const matrix = page.getByRole("region", { name: "Fault matrix" });
  const inspector = page.getByRole("region", { name: "Assertion inspector" });
  await expect(plan.locator("[data-plan]")).toHaveAttribute(
    "data-plan",
    report.suite.baseline.selected.join(","),
  );
  await expect(plan).toContainText("9 / 10");
  await expect(inspector).toContainText("0 caught across 3 changed outcomes");
  await matrix.getByRole("button", { name: /^T04/ }).click();
  await expect(inspector).toContainText("Same detection set · T12");
  await matrix.getByRole("button", { name: /^T06/ }).press("Enter");
  await inspector.getByRole("button", { name: "F10" }).click();
  await expect(inspector).toContainText("ids · unchecked");
  await expect(inspector).toContainText("[X, Y] → [X, misfiled]");
  await plan.getByLabel("Assert debit IDs").check();
  await expect(plan).toContainText("10 / 10");
  await expect(inspector).toContainText("ids · checked");
  await inspector.getByText("What does each assertion contribute?").click();
  await expect(inspector).toContainText("ids · F10");
});

test("quarantine keeps ownership, restores expired coverage and exports a Python-replayable plan", async ({
  page,
}) => {
  await page.goto("/research#quarantine");
  const editor = page.getByRole("region", { name: "Quarantine editor" });
  const plan = page.getByRole("region", { name: "Minimum regression plan" });
  const log = page.getByRole("region", { name: "Quarantine register" });
  await expect(editor).toContainText("F3 · A rejection changes the balance");
  await editor.getByLabel("Owner").fill("  ");
  await editor.getByLabel("Reason").fill("Fixture investigation");
  await editor.getByRole("button", { name: "Quarantine test" }).click();
  await expect(editor.getByRole("alert")).toContainText("Supply an owner");
  await editor.getByLabel("Owner").fill("Payments QA");
  const expires = await editor.getByLabel("Expires on (UTC)").inputValue();
  await editor.getByRole("button", { name: "Quarantine test" }).click();
  await expect(log).toContainText("T07 · Payments QA");
  await expect(plan).toContainText("Detection lost to quarantine · F3");
  await page.reload();
  await expect(plan).toContainText("8 / 10");
  await expect(editor.getByLabel("Owner")).toHaveValue("Payments QA");
  await plan.getByLabel("Assert debit IDs").check();
  const file = page.waitForEvent("download");
  await page.getByRole("button", { name: "Export plan" }).click();
  const path = await (await file).path();
  const source = JSON.parse(await readFile(path, "utf8"));
  expect(source.plan.survivors).toEqual(["F3"]);
  const replay = execFileSync(
    ".venv/bin/python",
    ["-m", "assurance.research", "plan", path],
    { encoding: "utf8" },
  );
  expect(JSON.parse(replay)).toEqual(source.plan);
  await log.getByLabel("Review date (UTC)").fill(expires);
  await expect(log).toContainText("Expired");
  await expect(plan).toContainText("10 / 10");
  await log.getByRole("button", { name: "Restore T07" }).click();
  await expect(log).toContainText("No exceptions recorded");
});

test("invalid local data cannot silently remove checks, even on a narrow screen", async ({
  page,
}) => {
  await page.setViewportSize({ width: 320, height: 710 });
  await page.addInitScript(
    (key) => localStorage.setItem(key, '[{"id":"T06"}]'),
    storageKey,
  );
  await page.goto("/research#suite");
  await expect(page.getByRole("main").getByRole("alert")).toContainText(
    "Could not read",
  );
  await expect(page.locator("[data-plan]")).toContainText("T06");
  for (const id of ["suite", "quarantine", "investigation", "judgment"]) {
    await page.goto("/research#" + id);
    await expect(page.locator("main")).toHaveAttribute("data-research", id);
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth),
    ).toBeLessThanOrEqual(320);
  }
});

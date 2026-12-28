import { test, expect } from "@playwright/test";
import { readFile } from "node:fs/promises";
import { createHash } from "node:crypto";
import report from "../evaluation/trials/report.json";

test("AI trial packet and result downloads match the archived records", async ({
  page,
}) => {
  await page.goto("/trials");
  const cards = page.locator(".trial-participant");
  await expect(cards).toHaveCount(report.runs.length);
  for (const [i, run] of report.runs.entries()) {
    await expect(cards.nth(i).locator("h3")).toHaveText(run.name);
    await expect(cards.nth(i).locator(".trial-points strong")).toHaveText(
      run.points + "/8",
    );
    await expect(
      cards.nth(i).locator(".trial-track a[data-hit=true]"),
    ).toHaveCount(run.points);
    if (run.charge === null)
      await expect(cards.nth(i)).toContainText("Unknown");
  }
  const saved = page.waitForEvent("download");
  await page.getByRole("button", { name: "Recorded results" }).click();
  const file = await saved;
  expect(JSON.parse(await readFile(await file.path(), "utf8"))).toEqual(report);
  await page.getByRole("link", { name: "Add a response" }).click();
  const download = page.waitForEvent("download");
  await page.getByRole("button", { name: "Download packet" }).click();
  const packet = await download;
  const bytes = await readFile(await packet.path());
  expect(createHash("sha256").update(bytes).digest("hex")).toBe(
    report.packetHash,
  );
  expect(bytes.toString("utf8")).toBe(report.packet);
});

test("inspect a changed output and follow its matching control", async ({
  page,
}) => {
  const fault = report.cases.find((c) => !c.accepted.includes("SAFE"))!;
  const first = fault.accepted[0] as keyof typeof report.probes;
  const safe = report.cases.find((c) => c.accepted.includes("SAFE"))!;
  await page.goto("/trials");
  await page
    .locator(".trial-track a")
    .nth(fault.id - 1)
    .click();
  await expect(page).toHaveURL(new RegExp("#cases/" + fault.id + "$"));
  await expect(page.locator(".trial-cases h2").first()).toContainText(first);
  await expect(
    page.locator(".trial-probes button[aria-pressed=true]"),
  ).toContainText("Failed");
  await expect(page.locator(".trial-cases tbody td")).toHaveText([
    String(report.expected[first][0]),
    String(fault.results[first][0]),
    String(report.expected[first][1]),
    String(fault.results[first][1]),
  ]);
  await page
    .locator(".trial-picker a")
    .nth(safe.id - 1)
    .click();
  await expect(page.locator(".trial-cases h2").first()).toContainText(
    "All six probes pass",
  );
  await page.locator(".trial-probes button").last().click();
  await expect(
    page.locator(".trial-probes button[aria-pressed=true]"),
  ).toContainText("Passed");
  await page.goBack();
  await expect(
    page.locator(".trial-probes button[aria-pressed=true]"),
  ).toContainText("Failed");
});

test("manual labels share scoring, keep unknown costs and never leave the browser", async ({
  page,
}) => {
  const sent: string[] = [];
  page.on("request", (r) => {
    if (r.method() !== "GET") sent.push(r.url());
  });
  await page.goto("/trials#import");
  const input = page.getByLabel("Response JSON"),
    score = page.getByRole("button", { name: "Score practice reply" });
  const response = JSON.stringify({
    trial: report.trial,
    answers: report.cases.map((c) => c.accepted[0]),
  });
  for (const partial of [
    "{}",
    response.replace(report.trial, "wrong"),
    response.replace('{"trial"', '{"trial":"duplicate","trial"'),
    response.replace('"answers":', '"EXTRA":1,"answers":'),
  ]) {
    await input.fill(partial);
    await score.click();
    await expect(page.locator(".trial-error")).toBeVisible();
  }
  await input.fill(response);
  await page.getByLabel("Batch time").fill("-1");
  await score.click();
  await expect(page.locator(".trial-error")).toContainText("positive");
  await page.getByLabel("Batch time").fill("1.2");
  await score.click();
  await expect(page.locator(".trial-okay")).toContainText("ChatGPT · 8/8");
  await expect(input).toHaveValue("");
  await page.getByLabel("Product label").selectOption("Claude");
  await input.fill(
    JSON.stringify({ trial: report.trial, answers: Array(8).fill("SAFE") }),
  );
  await page.getByLabel("API charge").fill("0");
  await score.click();
  await expect(page.locator(".trial-okay")).toContainText(
    "Claude · " + (8 - report.faults) + "/8",
  );
  await page.getByRole("link", { name: "Review results" }).click();
  await expect(page.locator(".trial-participant")).toHaveCount(
    report.runs.length + 2,
  );
  await expect(
    page.locator(".trial-participant").nth(report.runs.length),
  ).toContainText("1.200 s");
  await expect(
    page.locator(".trial-participant").nth(report.runs.length),
  ).toContainText("Unknown");
  await expect(page.locator(".trial-participant").last()).toContainText(
    "$0.00",
  );
  await page.reload();
  await expect(page.locator(".trial-participant")).toHaveCount(
    report.runs.length,
  );
  expect(sent).toEqual([]);
});

test("all AI trial views fit narrow screens with long fingerprints and prompts", async ({
  page,
}) => {
  await page.setViewportSize({ width: 320, height: 800 });
  await page.addInitScript(() => localStorage.setItem("ri:theme", "dark"));
  for (const [view, selector] of [
    ["scores", ".trial-method"],
    ["cases", ".trial-probes"],
    ["import", ".trial-import"],
  ]) {
    await page.goto("/trials#" + view);
    await expect(page.locator(selector)).toBeVisible();
    await page.locator(".trial summary").last().click();
    await page.evaluate(() => document.fonts.ready);
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth),
    ).toBeLessThanOrEqual(320);
  }
});

test("primary and extension scoring agree with practice without changing the archive", async ({
  page,
}) => {
  await page.goto("/trials");
  await expect(page.locator(".trial-extension .trial-participant")).toHaveCount(
    report.runs.length - report.primaryRuns,
  );
  const desktop = page
    .locator(".trial-extension .trial-participant")
    .filter({ hasText: "Claude Sonnet 5.6" });
  await expect(desktop).toContainText("Desktop · Medium");
  await expect(desktop.locator(".trial-points strong")).toHaveText(
    report.runs[report.beforeDesktop].points + "/8",
  );
  await expect(desktop.locator(".trial-metrics b")).toHaveText([
    "5/5",
    "3/3",
    "Unknown",
    "Unknown",
  ]);
  await expect(page.locator(".trial-extension")).toContainText(
    "accessibility heading",
  );
  await page.getByRole("link", { name: "Compare a Claude reply" }).click();
  await expect(page.getByLabel("Product label")).toHaveValue("Claude");

  for (const row of report.runs) {
    await page.getByLabel("Response JSON").fill(row.raw);
    await page
      .getByRole("button", {
        name: /Score practice reply|Replace practice result/,
      })
      .click();
    if (row.issue) {
      await expect(page.locator(".trial-error")).toContainText("JSON");
    } else {
      await expect(page.locator(".trial-okay")).toContainText(
        row.points + "/8",
      );
    }
  }
  await page.getByRole("button", { name: "Clear practice" }).click();
  await expect(page.locator(".trial-okay")).toContainText("cleared");
  await page.getByRole("link", { name: "Review results" }).click();
  await expect(page.locator(".trial-participant")).toHaveCount(
    report.runs.length,
  );
});

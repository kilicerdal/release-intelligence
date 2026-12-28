import { test, expect } from "@playwright/test";
import { createHash } from "node:crypto";
import { readFile } from "node:fs/promises";
import study from "../evaluation/v12/challenge/report.json";

test("A valid-looking wrong fingerprint invalidates the entire replay and cannot leave a stale download", async ({
  page,
}) => {
  await page.goto("/decision#repair");
  const download = page.getByText("Download decision");
  await page.getByText("Run three controls").click();
  const receive = page.waitForEvent("download");
  await download.click();
  const payload = JSON.parse(
    await readFile(await (await receive).path(), "utf8"),
  );
  for (const { domain, fingerprint, ...observed } of payload.live.cases) {
    expect(domain).toBe("payments");
    const canonical = JSON.stringify(
      observed,
      Object.keys({ ...observed, ...observed.input }).sort(),
    )
      .replaceAll(",", ", ")
      .replaceAll(":", ": ");
    expect(createHash("sha256").update(canonical).digest("hex")).toBe(
      fingerprint,
    );
  }
  const endpoint = "**/api/field/run";
  let changes = 0;
  await page.route(endpoint, async (r) => {
    const response = await r.fetch();
    const data = await response.json();
    if (data.case === 2) {
      data.fingerprint = "0".repeat(64);
      changes++;
    }
    await r.fulfill({ response, json: data });
  });
  await page.getByText("Run again").click();
  await expect(page.locator("main [role=alert]")).toContainText(
    "remains blocked",
  );
  expect(changes).toBe(1);
  await expect(download).toHaveCount(0);
  await page.unroute(endpoint);
  await page.getByText("Run three controls").click();
  await expect(download).toBeVisible();
});

test("Reset discards pending results, clears prior choices and keeps the run", async ({
  page,
}) => {
  await page.goto("/decision?run=17#assertion");
  await page.getByText("Add total credits check").click();
  await page.getByText("Next · Impact").click();
  await page.locator(".dc-plot button").first().click();
  await page.getByText("Next · Repair").click();
  const endpoint = "**/api/field/run";
  let release!: () => void;
  const wait = new Promise<void>((r) => {
    release = r;
  });
  await page.route(
    endpoint,
    async (r) => {
      await wait;
      await r.continue();
    },
    { times: 1 },
  );
  const sent = page.waitForRequest(endpoint);
  await page.getByText("Run three controls").click();
  await sent;
  await page.getByText("Reset demo").click();
  await page.getByRole("button", { name: "Discard and reset" }).click();
  await expect(page).toHaveURL("/decision?run=17#overview");

  release();

  await page.locator(".dc-steps").getByText("Repair").click();
  const summary = page.getByRole("group", { name: "Review summary" });
  await expect(summary).toContainText("Total check omitted");
  await expect(summary).toContainText("100% exposure");
  await expect(page.getByText("Download decision")).toHaveCount(0);
  await page.getByText("Run three controls").click();
  await expect(page.getByText("Download decision")).toBeVisible();
});

test("Presenter follows the keyboard, pauses its timer and exits into the clean overview", async ({
  page,
}) => {
  await page.clock.install();
  await page.goto("/decision?run=8");
  await page.getByText("Present · 3 min").click();
  const scene = page.locator("main");
  await expect(scene).toHaveAttribute("data-slide", "0");
  await expect(page.locator("header")).toHaveCount(0);
  await page.getByText("Pause", { exact: true }).click();
  const timer = page.getByRole("timer"),
    stamp = await timer.innerText();
  await page.clock.fastForward(35000);
  await expect(timer).toHaveText(stamp);
  await page.keyboard.press("ArrowRight");
  await expect(scene).toHaveAttribute("data-slide", "1");
  await page.keyboard.press("ArrowLeft");
  await page.keyboard.press("End");
  await expect(scene).toHaveAttribute("data-slide", "5");
  await page.keyboard.press("Home");
  await expect(scene).toHaveAttribute("data-slide", "0");
  await page.getByText("Resume", { exact: true }).click();
  for (let k = 1; k <= 5; k++) {
    await page.clock.fastForward(30500);
    await expect(scene).toHaveAttribute("data-slide", String(k));
  }
  await page.clock.fastForward(30500);
  await expect(timer).toHaveText("3:00 / 3:00");
  await expect(page.getByText("Tour complete", { exact: false })).toBeVisible();
  await page.getByRole("button", { name: "Restart tour" }).click();
  await expect(scene).toHaveAttribute("data-slide", "0");
  await page.keyboard.press("Escape");
  await expect(page).toHaveURL("/decision?run=8#overview");
  await expect(page.locator("header")).toBeVisible();
});

test("An executive can distinguish blanket rejection from the shared cap", async ({
  page,
}) => {
  await page.goto("/decision#compare");
  const cards = page.locator(".sc-policy");
  await expect(cards).toHaveCount(3);
  await expect(cards.nth(1)).toContainText("$40.00 missing");
  await expect(cards.nth(2)).toContainText("3 of 3 controls");
  await page.getByRole("button", { name: /One cent over/ }).click();
  await expect(cards.first()).toContainText("$0.01 over limit");
  await expect(cards.nth(1)).toContainText("Matches this case");
  await page.getByRole("button", { name: /Overpayment/ }).click();
  await expect(cards.first()).toContainText("$10.00 over limit");
  await page.getByText("Verify live").click();
  await expect(page.getByText("Run three controls")).toBeVisible();
});

test("Independent arithmetic keeps scripted and recorded evidence separate", async ({
  page,
}) => {
  await page.goto("/decision#counsel");
  const receipt = page.getByLabel("Charge receipt");
  await expect(receipt.locator("option")).toHaveCount(study.n);
  await page.getByLabel("Evidence source").selectOption("1");
  await expect(receipt.locator("option")).toHaveCount(study.controls.length);
  await expect(page.locator(".sc-facts")).toContainText("Scripted control");
  for (const [index, row] of study.controls.entries()) {
    await receipt.selectOption(String(index));
    for (let step = 1; step < row.steps.length; step++)
      await page.getByText("Next calculation step").click();
    await expect(page.locator(".sc-reasoning")).toContainText("PASS → REVIEW");
    await expect(page.locator(".sc-reasoning")).toContainText(row.reason);
  }
  await page.getByLabel("Evidence source").selectOption("0");
  await expect(page.locator(".sc-reasoning")).toHaveCount(0);
  const total = page.locator(".sc-cost tbody tr").last();
  await expect(total.locator("td")).toHaveText([
    String(study.before.minutes),
    String(study.after.minutes),
  ]);
  await page.getByLabel("Minutes per missed error").fill("0");
  await page.getByLabel("Minutes per review").fill("3");
  await expect(total.locator("td")).toHaveText([
    String(3 * study.before.reviews),
    String(3 * study.after.reviews),
  ]);
  await page.getByText("Use defaults").click();
  await expect(total.locator("td")).toHaveText([
    String(study.before.minutes),
    String(study.after.minutes),
  ]);
});

test("All presentation, comparison and AI views fit a phone", async ({
  page,
}) => {
  await page.setViewportSize({ width: 320, height: 660 });
  await page.emulateMedia({ reducedMotion: "reduce" });
  for (const slug of [
    "present",
    "present-merge",
    "present-rule",
    "present-impact",
    "present-compare",
    "present-repair",
    "compare",
    "counsel",
  ]) {
    await page.goto("/decision#" + slug);
    await expect(page.locator("main")).toHaveAttribute("data-decision", slug);
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth - innerWidth,
      ),
      slug,
    ).toBeLessThanOrEqual(0);
  }
});

test("A busy replay has bounded retries and an ordinary service failure stops immediately", async ({
  page,
}) => {
  await page.goto("/decision#repair");
  const attempts: number[] = [];
  const endpoint = "**/api/field/run";
  let status = 429;
  await page.route(endpoint, async (r) => {
    attempts.push(r.request().postDataJSON().index);
    await r.fulfill({ status, json: { detail: "unavailable" } });
  });
  const run = page.getByText("Run three controls");
  const alert = page.locator("main [role=alert]");
  await run.click();
  await expect(alert).toContainText("remains blocked");
  expect(attempts).toEqual([0, 0, 0]);
  status = 500;
  await run.click();
  await expect.poll(() => attempts.length).toBe(4);
  await expect(alert).toContainText("remains blocked");
  expect(attempts).toEqual([0, 0, 0, 0]);
  await expect(page.getByText("Download decision")).toHaveCount(0);
  await page.unroute(endpoint);
  await run.click();
  await expect(page.getByText("Download decision")).toBeVisible();
});

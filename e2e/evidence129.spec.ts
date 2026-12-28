import { expect, test, type Page } from "@playwright/test";
import { execFileSync } from "node:child_process";
import { readFile } from "node:fs/promises";
import { createHash } from "node:crypto";
import saved from "../evaluation/v12.6/postgres.json";
import decision from "../evaluation/v12.4/review.json";
import omission from "../evaluation/v12.6/omitted.json";

const original = "Saved decision JSON";
const second = "Comparison JSON";
async function upload(page: Page, file: unknown, comparison = false) {
  await page.getByLabel(comparison ? second : original).setInputFiles({
    name: "Payment 482 · " + "Long name ".repeat(12) + ".json",
    mimeType: "application/json",
    buffer: Buffer.from(typeof file === "string" ? file : JSON.stringify(file)),
  });
}

async function fits(page: Page) {
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth - innerWidth,
    ),
  ).toBeLessThanOrEqual(0);
}

test("A live PostgreSQL report verifies in Python and reopens as historical evidence", async ({
  page,
}) => {
  await page.goto("/decision#database");
  await page.getByText("Run 12 trials").click();
  await expect(page.getByText("Save all trials")).toBeVisible({
    timeout: 15000,
  });
  await page.getByRole("button", { name: /Portal first/ }).click();
  await page.getByRole("button", { name: /One cent over/ }).click();
  const download = page.waitForEvent("download");
  await page.getByText("Save all trials").click();
  const path = await (await download).path();
  const raw = await readFile(path, "utf8");
  const data = JSON.parse(raw);
  const result = JSON.parse(
    execFileSync(
      ".venv/bin/python",
      ["-m", "scripts.check_review", path, "--json"],
      { encoding: "utf8" },
    ),
  );
  expect(data.format).toBe("ri-refund-race-2");
  expect(result).toMatchObject({
    verification: "VERIFIED",
    trialsVerified: 12,
    waitsObserved: 12,
    candidateViolations: 4,
    guardMatches: 6,
    focus: { portalRequest: 4001, firstWriter: "Portal" },
    checksum: data.checksum,
  });
  const requests: string[] = [];
  page.on("request", (r) => {
    if (r.method() === "POST") requests.push(r.url());
  });
  await page.getByText("Open review").click();
  await upload(page, raw);
  await expect(
    page.getByText("Saved database trials", { exact: true }),
  ).toBeVisible();
  await expect(page.getByText("$40.01 posted · $59.99 left")).toBeVisible();
  await expect(page.getByText("Restore review", { exact: true })).toHaveCount(
    0,
  );
  await page.getByText("Inspect all 12 saved trials").click();
  await expect(
    page.locator("ol li").filter({ hasText: "Wait recorded" }),
  ).toHaveCount(12);
  for (const width of [320, 390, 768, 1280]) {
    await page.setViewportSize({ width, height: 750 });
    await fits(page);
  }
  await page.getByText("Database trials", { exact: true }).click();
  await expect(page.getByText("Planned sequence")).toBeVisible();
  expect(requests).toEqual([]);
});

test("Decision comparison explains added coverage and the different customer exposure", async ({
  page,
}) => {
  await page.addInitScript(() => localStorage.setItem("ri:theme", "dark"));
  await page.goto("/decision#review");
  await upload(page, omission);
  await upload(page, decision, true);
  const panel = page.getByRole("region", { name: "Evidence changes" });
  await expect(
    panel
      .getByRole("row")
      .filter({ hasText: "Total credits" })
      .getByRole("cell"),
  ).toHaveText(["Omitted", "Failed"]);
  await expect(
    panel
      .getByRole("row")
      .filter({ hasText: "Excess credits" })
      .getByRole("cell"),
  ).toHaveText(["$100.00", "$10.00"]);
  await expect(panel).toContainText(
    "The second review tested the combined credits",
  );
  await expect(panel).toContainText("Both files block the candidate");
  for (const width of [320, 390, 768, 1280]) {
    await page.setViewportSize({ width, height: 750 });
    await fits(page);
  }
  await upload(page, omission, true);
  await expect(
    panel.getByText(/same selections and recorded outcomes/),
  ).toBeVisible();
  await upload(page, saved, true);
  await expect(page.getByRole("main").getByRole("alert")).toContainText(
    "two database reports",
  );
  await expect(panel).toHaveCount(0);
  await expect(page.getByText("Verified saved review")).toBeVisible();
  await upload(page, decision, true);
  await page.getByText("Close comparison").click();
  await expect(panel).toHaveCount(0);
  await expect(page.getByText("Restore review", { exact: true })).toBeVisible();
});

test("A changed time is isolated from credit decisions and legacy focus stays unknown", async ({
  page,
}) => {
  await page.goto("/decision#review");
  await upload(page, saved);
  const old: Record<string, unknown> = structuredClone(saved);
  delete old.focus;
  delete old.checksum;
  old.format = "ri-refund-race-1";
  (old.trials as typeof saved.trials)[0].secondUpdateMicros += 1;
  await upload(page, old, true);
  const panel = page.getByRole("region", { name: "Evidence changes" });
  await expect(panel).toContainText(
    "Earlier reports left the selection unknown",
  );
  await expect(panel).toContainText("identical committed credits");
  await panel.getByText("1 of 12 update times differ").click();
  await expect(
    panel.getByRole("table").last().locator('[data-change="true"]'),
  ).toHaveCount(1);
  await page.setViewportSize({ width: 320, height: 760 });
  await fits(page);
  await upload(page, decision, true);
  await expect(page.getByRole("main").getByRole("alert")).toContainText(
    "two decisions",
  );
  await upload(page, old);
  await expect(page.getByText(/Earlier reports did not record/)).toBeVisible();
});

function seal(report: typeof saved) {
  const { checksum, ...body } = report;
  const ordered = JSON.stringify(body, (_k, v) =>
    v && typeof v === "object" && !Array.isArray(v)
      ? Object.fromEntries(
          Object.entries(v).sort(([a], [b]) => (a < b ? -1 : 1)),
        )
      : v,
  );
  return {
    ...body,
    checksum: createHash("sha256").update(ordered).digest("hex"),
  };
}

test("Altered records cannot leave a previous comparison visible even with a new checksum", async ({
  page,
}) => {
  await page.goto("/decision#review");
  await upload(page, saved);
  const altered = structuredClone(saved);
  altered.focus.firstWriter = "Wallet";
  altered.focus.portalRequest = 5000;
  const adjusted = seal(altered);
  await upload(page, adjusted, true);
  const panel = page.getByRole("region", { name: "Evidence changes" });
  await expect(panel).toContainText("Overpayment");
  await expect(
    panel
      .getByRole("row")
      .filter({ hasText: "Guard posted" })
      .getByRole("cell"),
  ).toHaveText(["$40.01", "$60.00"]);
  const noWait = structuredClone(saved);
  noWait.trials[11].waitObserved = false;
  const balance = structuredClone(saved);
  balance.trials[2].attempts[1].balance++;
  const damaged = JSON.stringify(saved);
  for (const invalid of [
    altered,
    seal(noWait),
    seal(balance),
    damaged.replace('"sessions":', '"sessions":2,"sessions":'),
    damaged.replace("-1000", "-1e3"),
    damaged.replace('"remaining":0', '"remaining":-0'),
  ]) {
    await upload(page, adjusted, true);
    await expect(panel).toBeVisible();
    await upload(page, invalid, true);
    await expect(page.getByText("Second file rejected.")).toBeVisible();
    await expect(panel).toHaveCount(0);
  }
  await upload(page, adjusted, true);
  await expect(panel).toBeVisible();
  await upload(page, seal(noWait));
  await expect(page.getByText("Decision not restored.")).toBeVisible();
  await expect(
    page.getByText("Saved database trials", { exact: true }),
  ).toHaveCount(0);
  await expect(panel).toHaveCount(0);
});

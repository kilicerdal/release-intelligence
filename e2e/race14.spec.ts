import { expect, test, type Locator } from "@playwright/test";
import { pathToFileURL } from "node:url";
import { resolve } from "node:path";
import recorded from "../evaluation/v14/race.json";

const offline =
  pathToFileURL(resolve("demo/interactive/index.html")).href + "#race";
const button = (panel: Locator, name: string) =>
  panel.getByRole("button", { name, exact: true });
const checkpoint = (panel: Locator, label: string) =>
  panel
    .getByRole("table", { name: "Predicted and observed schedule" })
    .getByRole("row")
    .filter({ hasText: label })
    .getByRole("cell");

test("A blocked refund can branch to rollback before a live PostgreSQL replay", async ({
  page,
}) => {
  const requests: string[] = [];
  page.on("request", (request) => {
    if (request.url().endsWith("/field/race"))
      requests.push(request.postData() ?? "");
  });
  await page.goto("/decision#database");
  const panel = page.locator("[data-race14]");
  await page
    .getByRole("button", { name: /Step through a refund race/ })
    .press("Enter");
  await expect(
    panel.getByRole("heading", { name: "Race the refunds" }),
  ).toBeFocused();
  const next = button(panel, "Next step");
  for (const title of [
    "Portal reads $100.00",
    "Wallet locks the row",
    "Portal is blocked",
  ]) {
    await next.press("Enter");
    await expect(panel.getByRole("heading", { name: title })).toBeVisible();
  }
  await expect(panel.locator('[data-blocked="true"]')).toHaveText(
    "Portal Waiting on Wallet",
  );
  await expect(panel.getByRole("status")).toHaveText(
    "Step 4 of 7. Portal is blocked. Portal tries to update the same row. Wallet must commit or roll back before this update can finish.",
  );
  await expect(checkpoint(panel, "Final balance")).toHaveText(["-$10.00", "—"]);
  await button(panel, "Roll back instead").press("Space");
  await expect(
    panel.getByRole("heading", { name: "Wallet rolls back" }),
  ).toBeVisible();
  await expect(next).toBeFocused();
  await expect(panel.getByRole("status")).toContainText(
    "Step 5 of 7. Wallet rolls back.",
  );
  await expect(checkpoint(panel, "Final balance")).toHaveText(["$50.00", "—"]);
  expect(requests).toEqual([]);
  await button(panel, "Run in PostgreSQL").press("Enter");
  await expect(
    panel.getByRole("region", { name: "Schedule comparison" }),
  ).toBeFocused();
  await expect(checkpoint(panel, "Wallet credit")).toHaveText([
    "Rolled back",
    "Rolled back",
  ]);
  await expect(checkpoint(panel, "Portal credit")).toHaveText([
    "$50.00",
    "$50.00",
  ]);
  await expect(checkpoint(panel, "After release")).toHaveText([
    "$100.00",
    "$100.00",
  ]);
  expect(JSON.parse(requests[0])).toEqual({
    first: "Wallet",
    policy: "candidate",
    schedule: "rollback",
  });
  await button(panel, "Previous step").press("Enter");
  await button(panel, "Commit instead").press("Enter");
  await expect(
    panel.getByRole("heading", { name: "Wallet commits" }),
  ).toBeVisible();
  await expect(checkpoint(panel, "Wallet credit")).toHaveText(["$60.00", "—"]);
  await button(panel, "At update").click();
  await button(panel, "Run in PostgreSQL").click();
  await expect(checkpoint(panel, "Portal credit")).toHaveText([
    "Declined",
    "Declined",
  ]);
  await expect(checkpoint(panel, "Final balance")).toHaveText([
    "$40.00",
    "$40.00",
  ]);
});

test("The offline matrix compares all sixteen schedules without making HTTP requests", async ({
  page,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await page.route(/^https?:/, (route) => {
    errors.push(route.request().url());
    return route.abort();
  });
  await page.setViewportSize({ width: 320, height: 740 });
  await page.goto(offline);
  const panel = page.locator("[data-race14]");
  const check = button(panel, "Compare recording");
  await expect(button(panel, "Run in PostgreSQL")).toHaveCount(0);
  for (const timing of [
    "Wait and commit",
    "Roll back",
    "Stale read",
    "One at a time",
  ]) {
    await button(panel, timing).click();
    for (const channel of ["Wallet", "Portal"]) {
      await button(
        panel,
        channel === "Wallet" ? "Wallet · $60" : "Portal · $50",
      ).click();
      for (const policy of ["At read", "At update"]) {
        await button(panel, policy).click();
        await expect(panel.getByText(/Prediction matched/)).toHaveCount(0);
        await check.press("Enter");
        const expected =
          timing === "Roll back"
            ? channel === "Wallet"
              ? "$50.00"
              : "$40.00"
            : timing === "One at a time" || policy === "At update"
              ? channel === "Wallet"
                ? "$40.00"
                : "$50.00"
              : "-$10.00";
        const blocker =
          timing === "Wait and commit" || timing === "Roll back"
            ? channel
            : "No wait";
        await expect(checkpoint(panel, "Final balance")).toHaveText([
          expected,
          expected,
        ]);
        await expect(checkpoint(panel, "Blocked by")).toHaveText([
          blocker,
          blocker,
        ]);
        await expect(panel.getByText(/Prediction matched/)).toBeVisible();
        expect(
          await page.evaluate(
            () => document.documentElement.scrollWidth - innerWidth,
          ),
        ).toBeLessThanOrEqual(0);
      }
    }
  }
  expect(errors).toEqual([]);
});

for (const [label, url, run] of [
  ["Offline", offline, "Compare recording"],
  ["PostgreSQL", "/challenge#race", "Run in PostgreSQL"],
]) {
  test(
    label +
      " shows one deadlock victim, a full retry and a balanced four-leg journal",
    async ({ page }) => {
      await page.setViewportSize({ width: 320, height: 740 });
      await page.goto(url);
      const panel = page.locator("[data-race14]");
      await button(panel, "Deadlock + retry").press("Space");
      const next = button(panel, "Next step");
      for (let i = 0; i < 3; i++) await next.press("Enter");
      await expect(
        panel.getByRole("heading", { name: "A circular wait" }),
      ).toBeVisible();
      await expect(panel.locator('[data-blocked="true"]')).toHaveCount(2);
      await expect(checkpoint(panel, "Victim")).toHaveText([
        "Either writer",
        "—",
      ]);
      await next.press("Space");
      await next.press("Space");
      await expect(
        panel.getByRole("heading", { name: "Retry the whole transfer" }),
      ).toBeVisible();
      await button(panel, run).press("Enter");
      const journal = panel.getByRole("table", {
        name: "Committed transfer journal",
      });
      await expect(journal).toBeVisible({ timeout: 12000 });
      const victim = await checkpoint(panel, "Victim").last().innerText();
      expect(["Portal", "Wallet"]).toContain(victim);
      const survivor = victim === "Wallet" ? "Portal" : "Wallet";
      await expect(panel.getByText(/PostgreSQL aborted/)).toContainText(
        "40P01",
      );
      await expect(checkpoint(panel, "Retry")).toHaveText([
        "Aborted transfer",
        victim,
      ]);
      await expect(journal.getByRole("rowheader")).toHaveText([
        survivor,
        survivor,
        victim + " retry",
        victim + " retry",
      ]);
      await expect(checkpoint(panel, "Wallet balance")).toHaveText([
        "$90.00",
        "$90.00",
      ]);
      await expect(checkpoint(panel, "Portal balance")).toHaveText([
        "$110.00",
        "$110.00",
      ]);
      await expect(panel.getByText(/Four entries net/)).toContainText(
        "$200.00",
      );
      for (const width of [320, 390, 768, 1280]) {
        await page.setViewportSize({ width, height: 740 });
        expect(
          await page.evaluate(
            () => document.documentElement.scrollWidth - innerWidth,
          ),
        ).toBeLessThanOrEqual(0);
      }
      await button(panel, "Restart steps").press("Space");
      await expect(panel.locator(".r14-walk")).toContainText("Step 1 of 6");
    },
  );
}

test("A partial retry or a stale schedule cannot be presented as verified", async ({
  page,
}) => {
  const endpoint = "**/api/field/race";
  await page.goto("/challenge#race");
  const panel = page.locator("[data-race14]");
  const start = button(panel, "Run in PostgreSQL");
  await button(panel, "Deadlock + retry").click();
  const sample = recorded.find((row) => row.schedule === "deadlock")!;
  await page.route(endpoint, (route) => route.fulfill({ json: sample }));
  await start.click();
  await expect(panel.getByText(/Prediction matched/)).toBeVisible();
  await page.unroute(endpoint);
  const edited = structuredClone(sample);
  edited.final.legs!.pop();
  for (const json of [edited, recorded[0], { ...sample, sqlstate: "55P03" }]) {
    await page.route(endpoint, (route) => route.fulfill({ json }));
    await start.click();
    await expect(panel.getByRole("alert")).toContainText("Results withheld");
    await expect(checkpoint(panel, "Victim")).toHaveText([
      "Either writer",
      "—",
    ]);
    await expect(panel.getByText(/Prediction matched/)).toHaveCount(0);
    await page.unroute(endpoint);
  }
  await page.route(endpoint, (route) =>
    route.fulfill({ status: 403, json: {} }),
  );
  await start.click();
  await expect(panel.getByRole("alert")).toContainText("Only a reviewer");
});

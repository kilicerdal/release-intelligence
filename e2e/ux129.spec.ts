import { expect, test, type Page } from "@playwright/test";

const key = "ri:PAYMENT-482:draft:1?run=17";
const summary = (page: Page) =>
  page.getByRole("group", { name: "Review summary" });
const choice = (page: Page) =>
  page.getByText("Separate orders", { exact: true });
const present = (page: Page) => page.getByText("Present · 3 min");
const reset = (page: Page) => page.getByText("Reset demo");
const download = (page: Page) => page.getByText("Download decision");
const discard = (page: Page) =>
  page.getByRole("dialog", { name: "Discard this review?" });

async function prepare(page: Page) {
  await page.goto("/decision?run=17#change");
  await choice(page).click();
  await page.getByText("Next · Assertion").click();
  await page.getByText("Add total credits check").click();
  await page.getByText("Next · Impact").click();
  await page.locator(".dc-plot button").nth(1).click();
  await page.getByText("Next · Repair").click();
}
async function checkChoices(page: Page) {
  await expect(page).toHaveURL(/\/decision\?run=17#repair$/);
  await expect(summary(page)).toContainText("5% exposure");
  await expect(summary(page)).toContainText("Total check failed");
  await page.locator(".dc-steps").getByText("Change").click();
  await expect(choice(page)).toHaveAttribute("aria-pressed", "true");
}

test("Escape and Exit return to the exact investigation step with all three choices", async ({
  page,
}) => {
  await prepare(page);
  await present(page).click();
  await page.getByText("Pause", { exact: true }).click();
  await page.keyboard.press("ArrowRight");
  await expect(page.getByRole("main")).toHaveAttribute("data-slide", "1");
  await page.keyboard.press("Escape");
  await expect(
    page.getByRole("heading", { name: "Verify the repair" }),
  ).toBeFocused();
  await checkChoices(page);
  await present(page).click();
  await page.getByRole("button", { name: "Exit", exact: true }).click();
  await expect(page).toHaveURL(/\?run=17#change$/);
  await expect(choice(page)).toHaveAttribute("aria-pressed", "true");
  await page.getByText("Compare repairs").click();
  const boundary = page.getByRole("button", { name: /One cent over/ });
  await boundary.click();
  await present(page).click();
  await page.goBack();
  await expect(boundary).toHaveAttribute("aria-pressed", "true");
});

test("Reload resumes a tab draft without restoring completed replays or mixing run IDs", async ({
  page,
}) => {
  page.on("dialog", (dialog) => dialog.accept());
  await prepare(page);
  await page.getByText("Run three controls").click();
  await expect(download(page)).toBeVisible();
  const draft = await page.evaluate(
    (k) => JSON.parse(sessionStorage.getItem(k)!),
    key,
  );
  expect(draft).toEqual({
    view: "repair",
    selected: { combined: false, total: true, wave: 1 },
    saved: { combined: true, total: false, wave: 5 },
  });
  await page.reload();
  await expect(summary(page)).toContainText("Live replay pending");
  await expect(download(page)).toHaveCount(0);
  await checkChoices(page);
  await page.goto("/decision?run=18#repair");
  await expect(summary(page)).toContainText("Total check omitted");
  await expect(summary(page)).toContainText("100% exposure");
  await page.goto("/decision?run=17#repair");
  await checkChoices(page);
});

test("A reload during the tour remembers the return step and live verification uses the same choices", async ({
  page,
}) => {
  page.on("dialog", (dialog) => dialog.accept());
  await prepare(page);
  await page.locator(".dc-steps").getByText("Impact").click();
  await present(page).click();
  await expect(page.getByRole("timer")).toBeVisible();
  await page.keyboard.press("End");
  await expect(page.getByRole("main")).toHaveAttribute("data-slide", "5");
  await page.reload();
  await page.getByRole("button", { name: "Exit", exact: true }).click();
  await expect(page).toHaveURL(/\?run=17#impact$/);
  await expect(page.locator(".dc-plot button").nth(1)).toHaveAttribute(
    "aria-pressed",
    "true",
  );
  await present(page).click();
  await expect(page.getByRole("timer")).toBeVisible();
  await page.keyboard.press("End");
  await page.getByText("Open live verification").click();
  await checkChoices(page);
});

test("Dirty reset is reversible by keyboard and clears the draft only on confirmation", async ({
  page,
}) => {
  await page.setViewportSize({ width: 320, height: 680 });
  await page.addInitScript(() => localStorage.setItem("ri:theme", "dark"));
  await prepare(page);
  await page.getByText("Restart", { exact: true }).click();
  await expect(discard(page).getByText("Keep review")).toBeFocused();
  expect(
    await discard(page).evaluate((d) => d.scrollWidth - d.clientWidth),
  ).toBe(0);
  await page.keyboard.press("Escape");
  await expect(discard(page)).toHaveCount(0);
  await expect(summary(page)).toContainText("5% exposure");
  await reset(page).click();
  await page.getByText("Keep review").click();
  await expect(reset(page)).toBeFocused();
  await reset(page).click();
  await page.getByText("Discard and reset").click();
  await expect(page).toHaveURL(/\?run=17#overview$/);
  await expect(
    page.getByRole("link", { name: "Trace the Java change" }),
  ).toHaveAttribute("href", "/regression?run=17");
  await expect
    .poll(() => page.evaluate((k) => sessionStorage.getItem(k), key))
    .toBeNull();
  await reset(page).click();
  await expect(discard(page)).toHaveCount(0);
  await page.locator(".dc-steps").getByText("Repair").click();
  await expect(summary(page)).toContainText("100% exposure");
});

test("Restoring a file needs consent only when it replaces unsaved work", async ({
  page,
}) => {
  await prepare(page);
  await page.getByText("Open review").click();
  await page
    .getByLabel("Saved decision JSON")
    .setInputFiles("evaluation/v12.4/review.json");
  const restore = page.getByText("Restore review", { exact: true });
  await restore.click();
  await page.getByText("Keep review").click();
  await expect(restore).toBeVisible();
  await restore.click();
  await page.getByRole("button", { name: "Replace review" }).click();
  await expect(summary(page)).toContainText("Live replay pending");
  await page.locator(".dc-steps").getByText("Change").click();
  await expect(choice(page)).toHaveAttribute("aria-pressed", "false");
  await reset(page).click();
  await expect(page).toHaveURL(/\?run=17#overview$/);
  await expect(discard(page)).toHaveCount(0);
});

test("Entering a presentation interrupts a replay and a new export clears its prompt", async ({
  page,
}) => {
  await prepare(page);
  const pattern = "**/api/field/run";
  let resume!: () => void;
  const pending = new Promise<void>((resolve) => {
    resume = resolve;
  });
  await page.route(
    pattern,
    async (r) => {
      await pending;
      await r.abort();
    },
    { times: 1 },
  );
  const sent = page.waitForRequest(pattern);
  await page.getByText("Run three controls").click();
  await sent;
  await present(page).click();
  await expect(page.getByRole("timer")).toBeVisible();
  resume();
  await page.keyboard.press("Escape");
  await expect(page.getByText("Run three controls")).toBeEnabled();
  await expect(download(page)).toHaveCount(0);
  await expect(page.locator("main [role=alert]")).toHaveCount(0);
  await page.getByText("Run three controls").click();
  await expect(download(page)).toBeVisible();
  await reset(page).click();
  await page.getByText("Keep review").click();
  const pendingDownload = page.waitForEvent("download");
  await download(page).click();
  await pendingDownload;
  await reset(page).click();
  await expect(page).toHaveURL(/\?run=17#overview$/);
});

test("Invalid stored data and unavailable browser storage both fail safely", async ({
  page,
}) => {
  await page.addInitScript(
    (k) =>
      sessionStorage.setItem(
        k,
        JSON.stringify({
          selected: { combined: false, total: true, wave: -1 },
          saved: { combined: true, total: false, wave: 5 },
          view: "repair",
        }),
      ),
    key,
  );
  await page.goto("/decision?run=17#repair");
  await expect(summary(page)).toContainText("Total check omitted");
  await expect(summary(page)).toContainText("100% exposure");
  await page.evaluate(() =>
    Object.defineProperty(Storage.prototype, "setItem", {
      value: () => {
        throw new Error("blocked");
      },
    }),
  );
  await page.locator(".dc-steps").getByText("Assertion").click();
  await page.getByText("Add total credits check").click();
  await expect(page.getByText(/Tab storage is unavailable/)).toBeVisible();
  await expect
    .poll(() => page.evaluate((k) => sessionStorage.getItem(k), key))
    .toBeNull();
  await present(page).click();
  await page.getByRole("button", { name: "Exit", exact: true }).click();
  await expect(page.getByText("Remove total credits check")).toBeVisible();
  await reset(page).click();
  await expect(discard(page)).toBeVisible();
});

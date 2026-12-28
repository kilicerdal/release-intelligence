import { expect, test } from "@playwright/test";
import { checkInitialControl } from "./hydration";

test("The first phone screen shows both balances and an evidence-first decision path", async ({
  page,
  browserName,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/lab");
  for (const value of ["$975.00", "$950.00"]) {
    await expect(
      page.locator(".rl-total").getByText(value, { exact: true }),
    ).toBeInViewport({ ratio: 1 });
  }
  await page.getByText("Inspect the evidence").press("Enter");
  await expect(page.locator("#guide")).toBeFocused();
  await page.goto("/");
  await expect(page.getByText("Inspect the gap · SET-104")).toBeInViewport();
  await page.getByText("Inspect the gap · SET-104").focus();
  // WebKit on macOS uses Option+Tab to traverse links.
  const macWebKit = process.platform === "darwin" && browserName === "webkit";
  await page.keyboard.press(macWebKit ? "Alt+Tab" : "Tab");
  await expect(
    page.locator(".banner").getByText("settlement.py"),
  ).toBeFocused();
  await page.getByRole("button", { name: "Menu" }).press("Enter");
  const link = page.getByRole("link", { name: "Account portal" });
  await expect(link).toBeVisible();
  await link.press("Escape");
  await expect(page.getByRole("button", { name: "Menu" })).toBeFocused();
  await expect(link).toBeHidden();
});

for (const width of [320, 390, 768])
  test(
    "Phone case ledger keeps the method beside the case at " + width,
    async ({ page }) => {
      await page.setViewportSize({ width, height: 844 });
      await page.goto("/lab#study");
      const ledger = page.getByRole("region", { name: /Case, Change family/ });
      const row = ledger
        .getByRole("row")
        .filter({ has: page.getByRole("link", { name: "#8", exact: true }) });
      await expect(row.getByText("3B", { exact: true })).toBeVisible();
      await expect(row.getByText("Found by")).toBeVisible();
      await ledger.focus();
      await expect(ledger).toBeFocused();
      expect(
        await ledger.evaluate((n) => n.scrollWidth - n.clientWidth),
      ).toBeLessThanOrEqual(1);
      const snapshot = await ledger.ariaSnapshot();
      expect(snapshot).toContain('columnheader "Found by"');
      expect(snapshot).toContain('cell "3B"');
    },
  );

test("Queue preserves filters, review identity and return run", async ({
  page,
}) => {
  const search = page.getByRole("searchbox", { name: "Search reviews" });
  await checkInitialControl(page, "/reviews", search);
  const list = page.locator(".queueBox");
  await expect(list.getByRole("link", { name: /Northstar/i })).toBeVisible();
  await expect(list.getByText(/Practice · Reconcile/)).toHaveCount(0);
  // Parcel is also in the unfiltered list. Follow the debounced search through
  // the real response before accepting a link for the selected release.
  const [filtered] = await Promise.all([
    page.waitForResponse((response) => {
      const url = new URL(response.url());
      return (
        response.request().method() === "GET" &&
        url.pathname === "/api/reviews" &&
        url.searchParams.get("q") === "parcel"
      );
    }),
    (async () => {
      await search.pressSequentially("parcel");
      await expect(search).toHaveValue("parcel");
      await expect(page).toHaveURL(/[?&]q=parcel(?:&|$)/);
    })(),
  ]);
  expect(filtered.status()).toBe(200);
  const result = await filtered.json();
  expect(result.total).toBe(1);
  expect(result.items).toHaveLength(1);
  const parcel = list.getByRole("link", { name: /parcel/i });
  await expect(parcel).toHaveAttribute(
    "href",
    /[?&]q=parcel&run=\d+#selected$/,
  );
  await expect(list.getByRole("link")).toHaveCount(1);
  const selected = new URL((await parcel.getAttribute("href"))!, page.url());
  expect(selected.searchParams.get("run")).toBe(String(result.items[0].id));
  await parcel.click();
  await expect(page).toHaveURL(selected.href);
  await expect(search).toHaveValue("parcel");
  await expect(page).toHaveTitle(/parcel.*27/i);
  const id = selected.searchParams.get("run");
  expect(id).toBeTruthy();
  await page.getByRole("link", { name: "Assessment", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: /500 g parcels/ }),
  ).toBeVisible();
  await expect(page).toHaveTitle(new RegExp("parcel.*27.*Run " + id, "i"));
  await page.goBack({ waitUntil: "commit" });
  await expect(page).toHaveURL(selected.href);
  await expect(search).toHaveValue("parcel");
  await expect(
    page.getByRole("heading", { name: /500 g parcels/ }),
  ).toBeVisible();
  await search.fill("nonexistent-test-project");
  await expect(page.getByText(/No reviews match/)).toBeVisible();
  await page.getByRole("button", { name: "Clear filters" }).click();
  await expect(list.getByRole("link", { name: /Northstar/i })).toBeVisible();
});

test("Anonymous review withholds the archive and protects an unfinished reply", async ({
  page,
}) => {
  const downloads: string[] = [];
  page.on("request", (r) => {
    if (r.url().includes("/api/lab/archive")) downloads.push(r.url());
  });
  await page.goto("/lab#review/5/study");
  await page.getByText("Add a manual response").click();
  const input = page.getByLabel("JSON reply");
  await input.fill('{"test":"exact"}');
  const tab = page.getByRole("link", { name: "AI study", exact: true });
  const rejected = page.waitForEvent("dialog").then(async (d) => {
    expect(d.message()).toMatch(/Discard/);
    await d.dismiss();
  });
  await tab.click();
  await rejected;
  await expect(input).toHaveValue('{"test":"exact"}');
  await expect(page).toHaveURL(/#review\/5\/study$/);
  expect(downloads).toEqual([]);
  page.once("dialog", (d) => d.accept());
  await tab.click();
  await expect(page.locator(".rl-bars")).toBeVisible();
});

for (const canReview of [true, false])
  test(
    "Receipt respects " +
      (canReview ? "reviewer identity" : "read-only access"),
    async ({ page }) => {
      await page.route("**/api/lab/viewer", (r) =>
        r.fulfill({ json: { name: "demo-reviewer", review: canReview } }),
      );
      await page.goto("/lab#replay/8");
      await page.getByRole("button", { name: "Run three versions" }).click();
      if (canReview) {
        await page
          .getByText("Human review · Create a practice receipt")
          .click();
        const input = page.getByLabel("Signed-in reviewer");
        await expect(input).toHaveValue("demo-reviewer");
        await expect(input).not.toBeEditable();
      } else {
        await expect(
          page.getByRole("heading", { name: "Read-only review" }),
        ).toBeVisible();
        await expect(
          page.getByText("Human review · Create a practice receipt"),
        ).toHaveCount(0);
      }
    },
  );
test("First sandbox failure is announced with a working retry", async ({
  page,
}) => {
  await page.route(
    "**/api/bank/accounts",
    (r) =>
      r.fulfill({
        status: 503,
        json: { detail: "The test service is restarting." },
      }),
    { times: 1 },
  );
  await page.goto("/portal");
  await page.getByText("Open account").click();
  await expect(page.getByRole("status")).toHaveText(
    "The test service is restarting.",
  );
  await page.getByText("Open account").click();
  await expect(page.getByLabel("Payment (USD)")).toBeVisible();
});

import { checkReportTags } from "./report-tags";
import { expect, test, type Page } from "@playwright/test";
import { pathToFileURL } from "node:url";
import { resolve } from "node:path";
import { readFile } from "node:fs/promises";
import { PDFDocument } from "pdf-lib";

const press = (page: Page, name: string) =>
  page.getByRole("button", { name, exact: true }).click();

async function downloadReport(page: Page) {
  const pending = page.waitForEvent("download", { timeout: 10000 });
  await press(page, "Download PDF");
  const result = await pending;
  expect(result.suggestedFilename()).toBe("Northstar-184-release-brief.pdf");
  const bytes = await readFile(await result.path());
  const file = await PDFDocument.load(bytes);
  checkReportTags(file);
  expect(file.getPageCount()).toBe(1);
  expect(file.getTitle()).toBe("Northstar | Executive release brief");
  expect(file.getCreator()).toContain("pdf-lib");
  expect(file.getPage(0).getSize()).toEqual({ width: 612, height: 792 });
}

test("a reviewer decides before the reveal and follows both evidence paths", async ({
  page,
}) => {
  await page.goto("/studio");
  await expect(page).toHaveTitle(/Your call/);
  await expect(page.locator(".st-case")).not.toContainText("$950");
  await press(page, "Approve release");
  await expect(page.locator(".st-checks")).toContainText("$950.00");
  await press(page, "Trace the impact");
  await expect(page).toHaveTitle(/Impact graph/);
  const graph = page.locator(".st-map button");
  await expect(graph).toHaveCount(5);
  for (let i = 0; i < 5; i++) {
    const title = await graph.nth(i).locator("b").innerText();
    await graph.nth(i).click();
    await expect(page.locator("#st-info h3")).toHaveText(title);
    await expect(page.locator("#st-info a")).toHaveAttribute("href", /^\//);
  }
  await page.locator(".st-nav a[href='#architecture']").click();
  await expect(graph).toHaveCount(6);
  await graph.nth(4).click();
  await expect(page.locator("#st-info a")).toHaveAttribute("href", "/arena");
  await page.goBack();
  await expect(graph).toHaveCount(5);
  await press(page, "Start over");
  await page.keyboard.press("Escape");
  await expect(page.getByRole("dialog")).not.toBeVisible();
  await press(page, "Start over");
  await press(page, "Reset tour");
  await expect(
    page.getByRole("heading", { name: "Would you ship it?" }),
  ).toBeVisible();
});

test("the synchronized replay stops on rejection and distinguishes the partial fix", async ({
  page,
}) => {
  await page.goto("/studio#simulator");
  const balance = page.locator(".st-amount");
  const builds = page.locator(".st-comparison>div");
  await press(page, "Next request");
  await expect(balance).toHaveText(["$975.00", "$975.00", "$975.00"]);
  await press(page, "Next request");
  await expect(balance).toHaveText(["$950.00", "$975.00", "$975.00"]);
  await press(page, "Previous request");
  await expect(page.locator(".st-result")).toContainText(
    "Confirmation missing",
  );
  await press(page, "$500.01");
  await page.getByLabel("Lost confirmations").selectOption("3");
  await press(page, "Request 4");
  await expect(builds.nth(1)).toContainText("409");
  await expect(builds.nth(1)).toContainText("Already stopped");
  await expect(builds.nth(2)).toContainText("200");
  await expect(balance).toHaveText(["$499.99", "$499.99", "$499.99"]);
  await page.getByLabel("After timeout").selectOption("stop");
  await press(page, "Request 1");
  await expect(
    page.getByRole("button", { name: "Next request" }),
  ).toBeDisabled();
  await press(page, "$1,000.01");
  await press(page, "Request 1");
  await expect(page.locator(".st-result")).toContainText("Insufficient funds");
  await page.getByLabel("Lost confirmations").selectOption("0");
  await expect(page.getByLabel("After timeout")).toBeDisabled();
  const field = page.getByLabel("Payment in USD");
  for (const value of ["", "0", "1.234", "-1", "1e3", "10000.01"]) {
    await field.fill(value);
    await expect(page.locator("#amount-error")).toBeVisible();
    await expect(balance).toHaveCount(0);
  }
  await field.fill("0.01");
  await press(page, "Request 1");
  await expect(balance.first()).toHaveText("$999.99");
});

test("motion controls pause, resume, reset and respect reduced motion", async ({
  page,
}) => {
  await page.emulateMedia({ reducedMotion: "no-preference" });
  await page.goto("/studio#simulator");
  await page.getByLabel("Lost confirmations").selectOption("3");
  await press(page, "Play requests");
  await press(page, "Pause");
  await expect(page.locator(".st-moving")).toHaveCount(1);
  await press(page, "Reset timeline");
  await expect(page.locator(".st-track [aria-current]")).toHaveText("Start");
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.getByLabel("Lost confirmations").selectOption("1");
  await press(page, "Play requests");
  await expect(page.locator(".st-track [aria-current]")).toHaveText(
    "Request 2",
  );
  await expect(page.locator(".st-moving")).toHaveCount(0);
  await expect(page.locator(".st-result")).toContainText("$25.00 missing");
});

test("challenge separates exposing a fault from supporting a citation", async ({
  page,
}) => {
  await page.goto("/studio#challenge");
  const tests = [
    "Lose two responses",
    "Spend the full balance",
    "Confirm once",
    "Exceed the balance",
  ];
  for (const [i, title] of tests.entries()) {
    await expect(page.locator(".st-pick-result")).toHaveCount(0);
    await page.getByRole("button", { name: new RegExp(title) }).click();
    await expect(page.locator(".st-pick-result")).toHaveCount(4);
    await expect(page.locator(".st-score").first()).toContainText(
      i + 1 + "/" + (i + 1),
    );
    if (i === 2) {
      await expect(page.locator(".st-pick-result").last()).toContainText(
        "Citation rejected",
      );
      await expect(page.locator(".st-pick-result").last()).toContainText(
        "Exposed",
      );
    }
    await press(page, i < 3 ? "Next round" : "View report");
  }
  await expect(page.locator(".st-report")).toContainText("4 practice rounds");
  await page
    .getByLabel("Final recommendation")
    .selectOption({ label: "Approve with exception" });
  await expect(page.locator(".st-report")).toContainText("Needs review");
  await downloadReport(page);
});

test("portable edition plays and exports from a local file with HTTP blocked", async ({
  page,
}) => {
  const external: string[] = [];
  page.on("request", (request) => {
    if (/^https?:/.test(request.url())) external.push(request.url());
  });
  await page.route(/^https?:/, (route) => route.abort());
  await page.goto(
    pathToFileURL(resolve("demo/interactive/index.html")).href + "#decision",
  );
  await press(page, "Dark mode");
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  await press(page, "Investigate first");
  // Move to the field as soon as it becomes available. A late route focus
  // used to steal this edit between selection and text entry in WebKit.
  await page.evaluate(() => {
    const observer = new MutationObserver(() => {
      const field =
        document.querySelector<HTMLInputElement>(".st-inputs input");
      if (!field) return;
      observer.disconnect();
      field.focus();
      field.select();
    });
    observer.observe(document.body, { childList: true, subtree: true });
  });
  await press(page, "Run the replay");
  const amount = page.getByLabel("Payment in USD");
  await expect(amount).toBeVisible();
  await page.evaluate(
    () =>
      new Promise<void>((resolve) =>
        requestAnimationFrame(() => requestAnimationFrame(() => resolve())),
      ),
  );
  await expect(amount).toBeFocused();
  await page.keyboard.insertText("333.33");
  await expect(amount).toHaveValue("333.33");
  await page.getByLabel("Lost confirmations").selectOption("3");
  await expect(amount).toHaveValue("333.33");
  await press(page, "Request 4");
  await expect(page.locator(".st-amount").first()).toHaveText("$0.01");
  await press(page, "View report");
  await expect(page.locator(".st-report")).toContainText("Investigate first");
  await downloadReport(page);
  expect(external).toEqual([]);
});

test("all six tour sections fit a narrow screen in either theme", async ({
  page,
}) => {
  await page.setViewportSize({ width: 320, height: 720 });
  await page.goto("/studio");
  await expect(page).toHaveTitle(/Your call/);
  const tabs = page.locator(".st-nav a");
  await expect(tabs).toHaveCount(6);
  for (const theme of ["light", "dark"]) {
    await page.evaluate(
      (t) => (document.documentElement.dataset.theme = t),
      theme,
    );
    for (let i = 0; i < 6; i++) {
      await tabs.nth(i).click();
      await expect(tabs.nth(i)).toHaveAttribute("aria-current", "page");
      await page.evaluate(() => document.fonts.ready);
      expect(
        await page.evaluate(() => document.documentElement.scrollWidth),
      ).toBeLessThanOrEqual(320);
    }
  }
});

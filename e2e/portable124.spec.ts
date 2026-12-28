import { expect, test, type Page } from "@playwright/test";
import { readFile } from "node:fs/promises";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";
import bills from "../evaluation/v12/challenge/report.json";
import benchmark from "../evaluation/v10/benchmark.json";
import type { Row } from "../app/decision/replay";

const tour = "demo/interactive/index.html";
const file = pathToFileURL(resolve(tour)).href;
const url = "http://127.0.0.1:4031/release-intelligence/";
const samples = benchmark.domains
  .find((d) => d.domain === "payments")!
  .samples.slice(0, 3) as Pick<
  Row,
  "input" | "candidate" | "repair" | "expected"
>[];
const money = (amount: number) => "$" + (amount / 100).toFixed(2);
async function offline(page: Page, document?: string) {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("request", (request) => {
    if (
      /^https?:/.test(request.url()) &&
      request.url().split("#")[0] !== document
    )
      errors.push(request.url());
  });
  await page.route(/^https?:/, async (r) => {
    if (
      document &&
      r.request().url().split("#")[0] === document &&
      r.request().isNavigationRequest()
    ) {
      await r.fulfill({
        body: await readFile(tour),
        contentType: "text/html; charset=utf-8",
      });
    } else {
      errors.push("Unexpected request");
      await r.abort();
    }
  });
  return errors;
}

async function fits(page: Page) {
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth - innerWidth,
    ),
  ).toBeLessThanOrEqual(0);
}

test("Offline policies account for a valid split, the cap and a one-cent overpayment", async ({
  page,
}) => {
  const errors = await offline(page);
  await page.setViewportSize({ width: 320, height: 780 });
  await page.goto(file + "#compare");
  const buttons = page
    .getByRole("group", { name: "Refund scenario" })
    .getByRole("button");
  const cards = page.locator(".px-policy");
  await expect(cards).toHaveCount(3);
  await expect(cards.nth(1)).toContainText("$40.00 missing");
  await expect(cards.last()).toContainText("3 of 3 controls");
  for (const [i, row] of samples.entries()) {
    await buttons.nth(i).press("Enter");
    await expect(buttons.nth(i)).toHaveAttribute("aria-pressed", "true");
    const actual = [row.candidate, row.input.requests.slice(0, 1), row.repair];
    for (const [k, amounts] of actual.entries()) {
      const card = cards.nth(k);
      await expect(card).toContainText(
        amounts.map(money).join(" + ") + " posted",
      );
      await expect(card).toHaveAttribute(
        "data-match",
        String(JSON.stringify(amounts) === JSON.stringify(row.expected)),
      );
    }
    await fits(page);
  }
  await expect(cards.first()).toContainText("$0.01 over limit");
  await expect(page.locator(".px-limit")).toContainText("$60.00 total");
  expect(errors).toEqual([]);
});

test("A recorded utility charge reveals the four-cent error one step at a time without a model", async ({
  page,
}) => {
  const errors = await offline(page);
  await page.setViewportSize({ width: 390, height: 780 });
  await page.goto(file + "#counsel");
  const evidence = page.locator("[data-exercise=counsel]");
  const bill = bills.rows.find((r) => r.id === "C72873")!;
  await expect(evidence).toContainText(bill.id);
  await expect(evidence).toContainText(bill.rule);
  await expect(evidence.locator("dd")).toHaveText([
    money(bill.observed),
    money(bill.asserted),
    money(bill.calculated),
    bill.before,
  ]);
  for (let i = 1; i <= bill.steps.length; i++) {
    await expect(evidence.locator("li")).toHaveText(bill.steps.slice(0, i));
    await fits(page);
    if (i < bill.steps.length) {
      await expect(evidence.locator(".px-answer")).toHaveCount(0);
      await evidence.getByText("Next calculation step").press("Space");
    }
  }
  await expect(evidence.locator(".px-answer")).toContainText(
    money(bill.independent),
  );
  await expect(evidence).toContainText("PASS → REVIEW");
  await expect(evidence).toContainText("$0.04");
  await page.getByRole("button", { name: "Dark mode" }).click();
  await expect(evidence).toContainText("PASS → REVIEW");
  await evidence.getByText("Replay calculation").click();
  await expect(evidence.locator(".px-answer")).toHaveCount(0);
  await expect(evidence.locator("li")).toHaveCount(1);
  expect(errors).toEqual([]);
});

test("The single HTML tour keeps the incident decision while trying both exercises at a nested path", async ({
  page,
}) => {
  const errors = await offline(page, url);
  await page.goto(url + "#incident");
  const navigation = page.getByRole("navigation", {
    name: "Offline exercises",
  });
  await page.getByRole("button", { name: "Approve release" }).click();
  await page.getByRole("button", { name: "Total credits" }).click();
  await navigation.getByText("Compare repairs").press("Enter");
  await expect(page.locator("[data-exercise=compare]")).toBeFocused();
  await page.getByText("Audit the AI recommendation").click();
  await expect(page.locator("[data-exercise=counsel]")).toBeFocused();
  await page.goBack();
  await expect(navigation.getByText("Compare repairs")).toHaveAttribute(
    "aria-current",
    "page",
  );
  await navigation.getByText("Incident room").click();
  await expect(
    page.getByRole("button", { name: "Total credits" }),
  ).toHaveAttribute("aria-pressed", "true");
  await expect(
    page.getByText("Defect detected", { exact: false }),
  ).toBeVisible();
  await navigation.getByText("AI audit").press("Enter");
  await expect(page).toHaveURL(url + "#counsel");
  await page.reload();
  await expect(page.getByText(/Receipt C72873/)).toBeVisible();
  expect(errors).toEqual([]);
});

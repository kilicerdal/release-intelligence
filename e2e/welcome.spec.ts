import { test, expect } from "@playwright/test";

test("The workspace directory keeps run context and restores keyboard focus", async ({
  page,
}) => {
  await page.goto("/start?run=17");
  const open = page.getByRole("button", { name: "Workspaces", exact: true });
  await open.click();
  const directory = page.getByRole("dialog", { name: "Workspaces" });
  await expect(directory.getByRole("link")).toHaveCount(31);
  await expect(
    directory.getByRole("link", { name: "Java regression" }),
  ).toHaveAttribute("href", "/regression?run=17");
  for (const [label, route] of [
    ["WebKit investigation", "/regression-story"],
    ["Engineering portfolio", "/portfolio"],
    ["Payment focus bug", "/regression-story/payment"],
    ["Engineering evidence", "/proof"],
    ["Model comparison", "/ai-evaluation"],
  ]) {
    await expect(
      directory.getByRole("link", { name: label, exact: true }),
    ).toHaveAttribute("href", route + "?run=17");
  }
  await expect(directory.locator("[aria-current=page]")).toHaveText(
    "Start here",
  );
  await page.keyboard.press("Escape");
  await expect(open).toBeFocused();
  await open.click();
  await directory.getByText("Incident room", { exact: true }).click();
  await expect(page).toHaveURL("/incident?run=17");
  await page.keyboard.press("Control+k");
  const input = page.getByRole("combobox", { name: "Search commands" });
  await input.fill("hiring manager");
  await input.press("Enter");
  await expect(page).toHaveURL("/start?run=17");
  for (const [route, section] of [
    ["/proof", "engineering"],
    ["/portfolio", "portfolio"],
    ["/regression-story/payment", "payment-focus"],
    ["/regression-story", "regression-story"],
    ["/ai-evaluation", "ai-evaluation"],
  ]) {
    await page.goto(route + "?run=17");
    await expect(page.locator("main")).toHaveAttribute(
      "data-exercise",
      section,
    );
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    await expect(
      page.getByRole("button", { name: "Workspaces", exact: true }),
    ).toBeVisible();
  }
});

test("Phone visitors can navigate all groups and close the directory", async ({
  page,
}) => {
  await page.setViewportSize({ width: 320, height: 640 });
  await page.goto("/start");
  const menu = page.getByRole("button", { name: "Menu" });
  await menu.click();
  await page.getByRole("button", { name: "Workspaces", exact: true }).click();
  const box = page.getByRole("dialog", { name: "Workspaces" });
  await expect(box.getByRole("link")).toHaveCount(31);
  expect(await box.evaluate((el) => el.scrollWidth <= el.clientWidth)).toBe(
    true,
  );
  await box.getByRole("button", { name: "Close workspaces" }).click();
  await expect(menu).toBeFocused();
});

test("The five-minute self-check scores first choices, explains the errors and restarts", async ({
  page,
}) => {
  await page.setViewportSize({ width: 320, height: 680 });
  await page.goto("/start?run=42");
  await page.getByRole("button", { name: "Start timer" }).click();
  await page.getByRole("button", { name: /Pause/ }).click();
  for (const [i, answer] of [1, 0, 1, 1, 1].entries()) {
    const options = page.locator(".ev-options > button");
    await options.nth(answer).click();
    if (i === 1) {
      await expect(page.locator(".ev-links a")).toHaveAttribute(
        "href",
        "/incident?run=42#canary",
      );
      await page.getByRole("button", { name: "Back" }).click();
      await expect(options.nth(1)).toHaveAttribute("aria-pressed", "true");
      await page.getByRole("button", { name: "Next" }).click();
    }
    await expect(page.locator(".ev-feedback strong")).toHaveText(
      i === 3 ? "Revisit this decision" : "Supported by the evidence",
    );
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth),
    ).toBeLessThanOrEqual(320);
    await page
      .getByRole("button", { name: i === 4 ? "See summary" : "Next" })
      .click();
  }
  await expect(page.locator("h1")).toContainText("4 of 5");
  await page.getByText("Revisit · Measure the damage").click();
  await expect(page.getByText(/needed 10 corrections/)).toBeVisible();
  await page.getByRole("button", { name: "Restart" }).click();
  await expect(page.locator(".ev-feedback")).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Start timer" })).toBeVisible();
});

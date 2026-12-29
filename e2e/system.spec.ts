import { expect, test } from "@playwright/test";

test("A light first visit, a persistent dark workspace and a reversible palette action", async ({
  page,
}) => {
  await page.emulateMedia({ colorScheme: "dark" });
  await page.goto("/");
  await expect(page.locator(".banner")).toBeVisible();
  const html = page.locator("html");
  await expect(html).toHaveAttribute("data-theme", "light");
  const canvas = () =>
    page.locator("body").evaluate((el) => getComputedStyle(el).backgroundColor);
  const light = await canvas();
  await page.getByRole("button", { name: "Switch to dark mode" }).click();
  await expect(html).toHaveAttribute("data-theme", "dark");
  const dark = await canvas();
  expect(dark).not.toBe(light);
  await page.goto("/lab");
  await expect(
    page.getByRole("button", { name: "Switch to light mode" }),
  ).toBeVisible();
  expect(await canvas()).toBe(dark);
  await page.keyboard.press("Control+k");
  const input = page.getByRole("combobox", { name: "Search commands" });
  await input.fill("theme");
  await input.press("Enter");
  await expect(html).toHaveAttribute("data-theme", "light");
  await page.reload();
  expect(await canvas()).toBe(light);
});

test("Commands preserve the current run across tabs and destinations", async ({
  page,
}) => {
  await page.goto("/");
  await expect(page).toHaveURL(/\?run=\d+$/);
  const search = new URL(page.url()).search;
  const trigger = page.getByRole("button", { name: /Open command palette/ });
  const input = page.getByRole("combobox", { name: "Search commands" });
  const dialog = page.getByRole("dialog", { name: "Command palette" });
  await trigger.click();
  await expect(input).toBeFocused();
  await input.fill("unavailable command");
  await expect(dialog.getByRole("status")).toContainText("No matches");
  await input.press("Enter");
  await expect(input).toBeFocused();
  await input.press("Escape");
  await expect(trigger).toBeFocused();
  await page.keyboard.press("Meta+k");
  await expect(input).toBeFocused();
  const selected = dialog.getByRole("option", { selected: true });
  await input.press("ArrowDown");
  await expect(selected).toContainText("Release decision");
  await input.press("ArrowDown");
  await expect(selected).toContainText("AI arena");
  await input.press("ArrowUp");
  await expect(selected).toContainText("Release decision");
  await input.press("ArrowUp");
  await expect(selected).toContainText("Interactive tour");
  await input.fill("test results");
  await input.press("Enter");
  await expect(dialog).toBeHidden();
  await expect(page).toHaveURL("/" + search + "#tests");
  await expect(
    page.getByRole("button", { name: /^Test results/ }),
  ).toBeFocused();
  await page.keyboard.press("Control+k");
  await input.fill("study");
  await dialog.getByRole("option", { name: /AI study/ }).click();
  await expect(page).toHaveURL("/lab" + search + "#study");
  await expect(page.locator(".rl-bars").first()).toBeVisible();
  await trigger.click();
  await input.fill("decision log");
  await input.press("Enter");
  await expect(page).toHaveURL("/" + search + "#log");
  await expect(page.locator("nav [aria-current]")).toContainText(
    "Decision log",
  );
});

test("The smallest phone retains both controls and a usable menu without storage", async ({
  page,
}) => {
  await page.setViewportSize({ width: 320, height: 640 });
  await page.addInitScript(() => {
    Object.defineProperty(window, "localStorage", {
      get() {
        throw new DOMException("Unavailable", "SecurityError");
      },
    });
  });
  await page.goto("/");
  await expect(page.locator(".banner")).toBeVisible();
  await page.getByRole("button", { name: "Switch to dark mode" }).click();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  await page.getByRole("button", { name: "Menu" }).click();
  const tour = page.getByRole("link", { name: "Interactive tour" });
  await expect(tour).toBeVisible();
  await expect(tour).toHaveAttribute("href", /^\/studio\?run=\d+$/);
  await page.getByRole("button", { name: /Open command palette/ }).click();
  const dialog = page.getByRole("dialog", { name: "Command palette" });
  await expect(dialog).toBeInViewport({ ratio: 1 });
  await expect(tour).toBeHidden();
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(320);
  await dialog.getByRole("button", { name: "Close command palette" }).click();
  await expect(dialog).toBeHidden();
});

test("Drafting through the palette opens the regular confirmation flow without saving", async ({
  page,
}) => {
  // Send the first shortcut at the earliest post-commit enabled control.
  // A passive listener effect can miss this event even though the page is visible.
  await page.addInitScript(() => {
    const observer = new MutationObserver(() => {
      const button =
        document.querySelector<HTMLButtonElement>(".reviewDecision");
      if (!button || button.disabled) return;
      observer.disconnect();
      window.dispatchEvent(
        new KeyboardEvent("keydown", {
          key: "k",
          ctrlKey: true,
          bubbles: true,
        }),
      );
    });
    observer.observe(document, {
      subtree: true,
      childList: true,
      attributes: true,
      attributeFilter: ["disabled"],
    });
  });
  await page.goto("/");
  await expect(
    page.getByRole("button", { name: "Record decision" }),
  ).toBeEnabled();
  const writes: string[] = [];
  page.on("request", (r) => {
    if (r.method() === "POST" && r.url().endsWith("/api/decisions"))
      writes.push(r.url());
  });
  const search = page.getByRole("combobox", { name: "Search commands" });
  await expect(search).toBeVisible();
  await search.press("Escape");
  await page.keyboard.press("Control+k");
  await search.fill("draft decision");
  await search.press("Enter");
  const draft = page.getByRole("dialog", { name: "Record decision" });
  await expect(draft).toBeVisible();
  await expect(draft.getByLabel("Reviewer")).toBeVisible();
  await page.keyboard.press("Control+k");
  await expect(search).toBeHidden();
  await expect(draft).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(draft).toBeHidden();
  expect(writes).toEqual([]);
});

test("A missing link keeps the chosen theme and offers a route back to evidence", async ({
  page,
}) => {
  await page.addInitScript(() => localStorage.setItem("ri:theme", "dark"));
  const response = await page.goto("/missing-release-page");
  expect(response?.status()).toBe(404);
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  await expect(
    page.getByRole("heading", { name: "Page not found" }),
  ).toBeVisible();
  await page.getByRole("link", { name: "Open review queue" }).click();
  await expect(
    page.getByRole("heading", { name: "Review queue" }),
  ).toBeVisible();
});

import { expect, test } from "@playwright/test";
import { pathToFileURL } from "node:url";
import { resolve } from "node:path";

const explorer =
  pathToFileURL(resolve("demo/interactive/index.html")).href + "#effectiveness";

for (const blocked of [false, true]) {
  test(
    "Explorer keeps a custom selection across Back and Forward " +
      (blocked ? "without storage" : "and across a tab reload"),
    async ({ page }) => {
      if (blocked)
        await page.addInitScript(() => {
          for (const key of ["localStorage", "sessionStorage"])
            Object.defineProperty(window, key, {
              get() {
                throw new DOMException("Unavailable", "SecurityError");
              },
            });
        });
      await page.setViewportSize({ width: 320, height: 720 });
      await page.goto(explorer);
      const status = page.getByRole("status");
      const selected = page.locator(
        '.sx-assertions button[aria-pressed="true"] code',
      );
      await expect(status).toContainText("0 of 2 detected");
      const original = await selected.allTextContents();
      expect(original).toHaveLength(4);
      await page.getByRole("button", { name: "Select all" }).press("Enter");
      await expect(status).toContainText("2 of 2 detected");
      await page
        .getByRole("link", { name: /Inspect the failing build/ })
        .first()
        .press("Enter");
      await expect(page.locator("main")).toHaveAttribute(
        "data-exercise",
        "java-regression",
      );
      await page.goBack();
      await expect(selected).toHaveCount(6);
      await expect(status).toContainText("2 of 2 detected");
      await page.goForward();
      await expect(page.locator("main")).toHaveAttribute(
        "data-exercise",
        "java-regression",
      );
      await page
        .getByRole("link", { name: "Test explorer", exact: true })
        .press("Enter");
      await expect(selected).toHaveCount(6);
      await page
        .getByRole("button", { name: /dueDayIsInclusive/ })
        .press("Space");
      await expect(status).toContainText("1 of 2 detected");
      const custom = await selected.allTextContents();
      expect(custom).toHaveLength(5);
      await page
        .getByRole("link", { name: /Inspect the failing build/ })
        .last()
        .click();
      await expect(page.locator("main")).toHaveAttribute(
        "data-exercise",
        "rebate-regression",
      );
      await page.goBack();
      await expect(selected).toHaveText(custom);
      if (!blocked) {
        await page.reload();
        await expect(selected).toHaveText(custom);
      }
      await page
        .getByRole("button", { name: "Original suites" })
        .press("Enter");
      await expect(selected).toHaveText(original);
      await page.reload();
      await expect(selected).toHaveText(original);
      await expect(status).toContainText("0 of 2 detected");
    },
  );
}

test("A stale or invalid stored selection cannot introduce unknown tests or alter outcomes", async ({
  page,
}) => {
  await page.goto(explorer);
  for (const value of [
    "{",
    JSON.stringify(["unrelated"]),
    JSON.stringify([
      "library.LoanTest::dueDayIsInclusive",
      "library.LoanTest::dueDayIsInclusive",
    ]),
    JSON.stringify({ detected: 2 }),
  ]) {
    await page.evaluate(
      (v) => sessionStorage.setItem("ri:tour:test-selection:1", v),
      value,
    );
    await page.reload();
    await expect(page.getByRole("status")).toContainText(
      "4 of 6 tests selected",
    );
    await expect(page.getByRole("status")).toContainText("0 of 2 detected");
  }
  await page.getByRole("button", { name: "Clear", exact: true }).click();
  await page.reload();
  await expect(page.getByRole("status")).toContainText("0 of 6 tests selected");
});

test("Rebate searches open the rounding case from both workspace and command searches without losing the run", async ({
  page,
}) => {
  const url = "/regression?run=17#rebate-candidate";
  const words = ["REBATE-7", "rebate", "rounding"];
  await page.goto("/regression?run=17#repair");
  await page.getByRole("button", { name: "Workspaces", exact: true }).click();
  const dialog = page.getByRole("dialog", { name: "Workspaces" });
  await expect(dialog.getByRole("link")).toHaveCount(31);
  const search = dialog.getByRole("searchbox");
  for (const word of words) {
    await search.fill(word);
    await expect(dialog.getByRole("link")).toHaveCount(1);
    await expect(
      dialog.getByRole("link", { name: /Rebate rounding/ }),
    ).toHaveAttribute("href", url);
  }
  await search.press("Enter");
  await expect(dialog).toBeHidden();
  await expect(page).toHaveURL(url);
  await expect(page.locator("main")).toHaveAttribute(
    "data-regression",
    "rebate-candidate",
  );

  await page.goto("/start?run=17");
  await page.getByRole("button", { name: /Open command palette/ }).click();
  const input = page.getByRole("combobox", { name: "Search commands" });
  for (const word of words) {
    await input.fill(word);
    await expect(page.getByRole("option")).toHaveCount(1);
    await expect(page.getByRole("option", { selected: true })).toContainText(
      "REBATE-7",
    );
  }
  await input.press("Enter");
  await expect(page).toHaveURL(url);
  await expect(page.locator("main")).toHaveAttribute(
    "data-regression",
    "rebate-candidate",
  );
  await page
    .getByRole("link", { name: "Release decision", exact: true })
    .click();
  await expect(page).toHaveURL("/decision?run=17");
});

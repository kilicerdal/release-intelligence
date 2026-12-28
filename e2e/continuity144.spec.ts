import { test, expect, type Page } from "@playwright/test";
import { pathToFileURL } from "node:url";
import { resolve } from "node:path";

const tour = pathToFileURL(resolve("demo/interactive/index.html")).href;
const button = (page: Page, name: string) =>
  page.getByRole("button", { name, exact: true });
const pick = (page: Page, index: number) =>
  page.locator("main .rv-option").nth(index).click();
async function workshop(page: Page, name: string) {
  const menu = page.locator(".rv-mobile summary");
  if (await menu.isVisible()) await menu.click();
  await page
    .getByRole("navigation", { name: "Workshop" })
    .getByRole("link", { name })
    .click();
}

for (const [edition, path] of [
  ["Offline", tour],
  ["Dashboard", "/challenge?run=17"],
] as const) {
  for (const blocked of [false, true]) {
    test(
      edition +
        " keeps answers, replay progress and note " +
        (blocked
          ? "when tab storage is denied"
          : "across reload and navigation"),
      async ({ page }) => {
        if (blocked)
          await page.addInitScript(() => {
            Object.defineProperty(window, "sessionStorage", {
              get() {
                throw new DOMException("Blocked", "SecurityError");
              },
            });
          });
        await page.setViewportSize({ width: 320, height: 730 });
        await page.goto(path + "#case-review");
        await pick(page, 0);
        await expect(page.locator(".rv-draft")).toContainText(
          blocked ? "Tab storage is unavailable" : "Saved in this tab",
        );
        await workshop(page, "Remove evidence");
        await expect(page.locator("main")).toHaveAttribute(
          "data-exercise",
          "proof-lab",
        );
        await page.goBack();
        await expect(page.locator(".rv-sheet")).toContainText(
          "Your call · Ship the change",
        );
        await button(page, "Next chapter").click();
        await pick(page, 0);
        await button(page, "Next chapter").click();
        await button(page, "Advance transaction").click();
        await workshop(page, "Confidence study");
        await workshop(page, "Five-minute review");
        if (!blocked) await page.reload();
        await expect(page.locator("#review-progress")).toContainText(
          "Recorded event 2 of 4",
        );
        await button(page, "Advance transaction").click();
        await button(page, "Advance transaction").click();
        await pick(page, 2);
        await button(page, "Next chapter").click();
        await pick(page, 1);
        await button(page, "Next chapter").click();
        const reason = page.getByLabel(/Reason for the release owner/);
        const note = "Reserve $50 & check rollback. <synthetic>";
        await reason.fill(note);
        await workshop(page, "Fix an AI test");
        await workshop(page, "Five-minute review");
        if (!blocked) await page.reload();
        await expect(reason).toHaveValue(note);
        expect(
          await page.evaluate(() =>
            dispatchEvent(new Event("beforeunload", { cancelable: true })),
          ),
        ).toBe(!blocked);
        await button(page, "Reset challenge").click();
        await button(page, "Keep my review").click();
        await expect(reason).toHaveValue(note);
        await button(page, "Reset challenge").click();
        await button(page, "Clear answers and restart").click();
        expect(
          await page.evaluate(() =>
            dispatchEvent(new Event("beforeunload", { cancelable: true })),
          ),
        ).toBe(true);
        await workshop(page, "Remove evidence");
        await page.goBack();
        await expect(page.locator("main .rv-option")).toHaveCount(2);
        await expect(page.locator(".rv-draft")).toHaveCount(0);
      },
    );
  }
}
test("Review drafts isolate dashboard runs and reject invalid stored choices", async ({
  page,
}) => {
  await page.goto("/challenge?run=17");
  await pick(page, 1);
  await page.goto("/challenge?run=18");
  await expect(page.locator("main .rv-option")).toHaveCount(2);
  await page.goto("/challenge?run=17");
  await expect(page.locator(".rv-sheet")).toContainText(
    "Your call · Hold for a tie case",
  );
  const key = "ri:practice:1:dashboard:17";
  for (const invalid of [
    "{",
    JSON.stringify({
      answers: [77],
      first: [77],
      step: 0,
      note: "invalid",
      review: 0,
      retry: false,
    }),
    JSON.stringify({
      answers: [0],
      first: [0],
      step: 9,
      note: "",
      review: 0,
      retry: false,
    }),
  ]) {
    await page.evaluate(
      ([k, v]) => sessionStorage.setItem(k, v),
      [key, invalid],
    );
    await page.reload();
    await expect(page.locator("main .rv-option")).toHaveCount(2);
    await expect
      .poll(() => page.evaluate((k) => sessionStorage.getItem(k), key))
      .toBeNull();
  }
});
test("Workshop directory and palette search all seven exercises and architecture with run context", async ({
  page,
}) => {
  await page.goto("/start?run=17");
  const links = [
    ["five-minute challenge", "Five-minute review", "case-review"],
    ["remove evidence", "Remove evidence", "proof-lab"],
    ["parcel", "Parcel pricing", "parcel"],
    ["deadlock", "Race the refunds", "race"],
    ["fix an AI test", "Fix an AI test", "model-test"],
    ["second opinion", "Second opinion", "second-opinion"],
    ["confidence study", "Confidence study", "model-study"],
    ["architecture", "Architecture", ""],
  ];
  await button(page, "Workspaces").click();
  const directory = page.getByRole("dialog", { name: "Workspaces" });
  for (const [keyword, label, fragment] of links) {
    await directory.getByRole("searchbox").fill(keyword);
    await expect(
      directory.getByRole("link", { name: label, exact: true }),
    ).toHaveAttribute(
      "href",
      fragment ? "/challenge?run=17#" + fragment : "/architecture?run=17",
    );
  }
  await directory.getByRole("searchbox").fill("deadlock");
  await directory.getByRole("searchbox").press("Enter");
  await expect(page).toHaveURL("/challenge?run=17#race");
  await expect(page.locator("main")).toHaveAttribute("data-exercise", "race");
  await page.getByRole("button", { name: /Open command palette/ }).click();
  const input = page.getByRole("combobox", { name: "Search commands" });
  for (const [keyword, label] of links) {
    await input.fill(keyword);
    await expect(page.getByRole("option", { selected: true })).toContainText(
      label,
    );
  }
  await input.fill("engineering report");
  await input.press("Enter");
  await expect(page).toHaveURL("/challenge?run=17#case-review");
  await expect(page.locator("main")).toHaveAttribute(
    "data-exercise",
    "case-review",
  );
});
